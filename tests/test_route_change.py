"""Constraint B / scenario 5: route change in the middle of the semester."""
from datetime import datetime

from transport.services.enrollment_service import EnrollmentError

from conftest import (active_pass, bus, card, first_stop, new_student, pay,
                      route, semester, staff)


def test_tc05_change_to_dearer_route(svc, clock):
    """Pay prorated difference; old pass works until paid, then rejected; new pass accepted."""
    student = new_student(svc)
    pay(svc, student, "R1")                                       # R1 = 20,000
    old_pass = active_pass(svc, student)

    clock.set(datetime(2027, 3, 14, 9, 0))                        # 63 of 125 days left
    sem = semester(svc)
    outcome = svc.route_changes.request(student, sem, route(svc, "R2").id, first_stop(svc, "R2").id)
    assert outcome.kind == "needs_payment"
    # (30000 - 20000) * 63 / 125 = 5040 -> 5040
    assert sem.remaining_days(clock.today()) == 63
    assert outcome.payment.amount == 5040

    # before paying, old pass still valid on R1 bus
    assert svc.passes.check(old_pass.code, bus(svc, "R1"), staff(svc)).valid

    paid = svc.payments.submit(outcome.payment.reference, student.id, card())
    assert paid.status == "paid"

    old_check = svc.passes.check(old_pass.code, bus(svc, "R1"), staff(svc))
    assert not old_check.valid and old_check.result == "revoked"
    new_pass = active_pass(svc, student)
    assert new_pass.code != old_pass.code and new_pass.route_id == route(svc, "R2").id
    assert svc.passes.check(new_pass.code, bus(svc, "R2"), staff(svc)).valid


def test_tc05b_change_to_cheaper_route_gives_refund(svc, clock):
    student = new_student(svc)
    pay(svc, student, "R2")                                       # 30,000
    old_pass = active_pass(svc, student)
    clock.set(datetime(2027, 3, 14, 9, 0))
    outcome = svc.route_changes.request(student, semester(svc), route(svc, "R3").id,
                                        first_stop(svc, "R3").id)
    assert outcome.kind == "switched"
    # (15000 - 30000) * 63 / 125 = -7560
    assert outcome.refund.amount == 7560 and outcome.refund.status == "pending"
    assert not svc.passes.check(old_pass.code, bus(svc, "R2"), staff(svc)).valid
    assert svc.passes.check(active_pass(svc, student).code, bus(svc, "R3"), staff(svc)).valid

    office = svc.repos.users.by_login_id("TO-01")
    done = svc.refunds.process(outcome.refund.id, office)
    assert done.status == "completed" and done.gateway_refund_id
    # processing twice does not pay twice
    assert svc.refunds.process(outcome.refund.id, office).gateway_refund_id == done.gateway_refund_id


def test_tc05c_stop_change_only(svc):
    student = new_student(svc)
    pay(svc, student, "R1")
    old = active_pass(svc, student)
    stop_b = svc.repos.routes.stops(route(svc, "R1").id)[1]
    outcome = svc.route_changes.request(student, semester(svc), route(svc, "R1").id, stop_b.id)
    assert outcome.kind == "stop_only"
    same = active_pass(svc, student)
    assert same.code == old.code and same.stop_id == stop_b.id


def test_tc05d_cancel_pending_change_keeps_old_pass(svc, clock):
    student = new_student(svc)
    pay(svc, student, "R1")
    old = active_pass(svc, student)
    svc.route_changes.request(student, semester(svc), route(svc, "R2").id, first_stop(svc, "R2").id)
    svc.route_changes.cancel_pending(student, semester(svc))
    assert active_pass(svc, student).code == old.code
    assert svc.passes.check(old.code, bus(svc, "R1"), staff(svc)).valid


def test_tc05e_cannot_have_two_pending_changes(svc):
    student = new_student(svc)
    pay(svc, student, "R1")
    svc.route_changes.request(student, semester(svc), route(svc, "R2").id, first_stop(svc, "R2").id)
    try:
        svc.route_changes.request(student, semester(svc), route(svc, "R3").id, first_stop(svc, "R3").id)
        assert False
    except EnrollmentError:
        pass
