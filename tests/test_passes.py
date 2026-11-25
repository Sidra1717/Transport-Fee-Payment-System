"""Scenario 6: expired, fake or other-route pass shown on a bus."""
from datetime import datetime

from conftest import active_pass, bus, new_student, pay, staff


def test_tc06_valid_pass(svc):
    student = new_student(svc)
    pay(svc, student, "R1")
    result = svc.passes.check(active_pass(svc, student).code, bus(svc, "R1"), staff(svc))
    assert result.valid and result.student.login_id == student.login_id


def test_tc06a_expired_pass(svc, clock):
    student = new_student(svc)
    pay(svc, student, "R1")
    code = active_pass(svc, student).code
    clock.set(datetime(2027, 5, 16, 8, 0))                       # day after semester end
    result = svc.passes.check(code, bus(svc, "R1"), staff(svc))
    assert not result.valid and result.result == "expired"
    assert "15 May 2027" in result.detail


def test_tc06b_fake_pass_bad_signature(svc):
    student = new_student(svc)
    pay(svc, student, "R1")
    real = active_pass(svc, student).code
    forged = real[:-1] + ("A" if real[-1] != "A" else "B")       # tamper with one character
    result = svc.passes.check(forged, bus(svc, "R1"), staff(svc))
    assert not result.valid and result.result == "fake"
    assert svc.passes.check("HELLO-123", bus(svc, "R1"), staff(svc)).result == "fake"


def test_tc06c_signed_but_never_issued(svc):
    code = svc.passes.generate_code()                            # correct format & signature, not in DB
    result = svc.passes.check(code, bus(svc, "R1"), staff(svc))
    assert not result.valid and result.title == "Pass not found"


def test_tc06d_other_route_pass(svc):
    student = new_student(svc)
    pay(svc, student, "R1")
    result = svc.passes.check(active_pass(svc, student).code, bus(svc, "R2"), staff(svc))
    assert not result.valid and result.result == "wrong_route"
    assert "R1" in result.detail and "R2" in result.detail


def test_tc06e_qr_url_is_accepted(svc):
    student = new_student(svc)
    pay(svc, student, "R1")
    code = active_pass(svc, student).code
    url = f"http://localhost:5000/staff/check?code={code}"
    assert svc.passes.check(url, bus(svc, "R1"), staff(svc)).valid
    assert svc.passes.check(code.lower(), bus(svc, "R1"), staff(svc)).valid


def test_tc06f_checks_are_logged(svc):
    svc.passes.check("NOT-A-PASS", bus(svc, "R1"), staff(svc))
    rows = svc.repos.pass_checks.recent_for_staff(staff(svc).id)
    assert rows[0]["result"] == "fake"
