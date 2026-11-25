"""Transport office features: verify, refund, reports, route/fee editing."""
from datetime import date, datetime

from conftest import (TIMEOUT_CAPTURED_CARD, active_pass, bus, csrf, new_student,
                      pay, register, route, semester, staff, web_login)


def office(svc):
    return svc.repos.users.by_login_id("TO-01")


def test_tc25_verify_payment_against_gateway(svc):
    student = new_student(svc)
    payment = pay(svc, student)
    assert svc.payments.verify(payment.id, office(svc)) is True
    p = svc.repos.payments.get(payment.id)
    assert p.verified_at and "Matches gateway" in p.verify_note


def test_tc26_cancel_and_refund(svc, app):
    student = new_student(svc)
    payment = pay(svc, student)
    code = active_pass(svc, student).code
    total = svc.refunds.cancel_and_refund(student, semester(svc), office(svc), "Left university")
    assert total == 20000
    assert svc.repos.payments.get(payment.id).status == "refunded"
    assert svc.passes.check(code, bus(svc, "R1"), staff(svc)).result == "revoked"
    # can register and pay again afterwards
    assert pay(svc, student).status == "paid"


def test_tc27_roster_and_defaulters(svc, clock):
    paid = new_student(svc, "23K-0001")
    unpaid = new_student(svc, "23K-0002")
    pay(svc, paid, "R1")
    register(svc, unpaid, "R1")
    sem = semester(svc)
    paid_rows, unpaid_rows = svc.reports.roster(route(svc, "R1").id, sem.id)
    assert [r["roll_no"] for r in paid_rows] == ["23K-0001"]
    assert [r["roll_no"] for r in unpaid_rows] == ["23K-0002"]

    assert svc.reports.defaulters(sem) == []                    # before due date
    clock.set(datetime(2027, 1, 28, 9, 0))
    d = svc.reports.defaulters(sem)
    assert len(d) == 1 and d[0]["days_late"] == 3 and d[0]["total_due"] == 20300

    by_route = {r["code"]: r for r in svc.reports.collection_by_route(sem.id)}
    assert by_route["R1"]["collected"] == 20000 and by_route["R1"]["paid_count"] == 1


def test_tc28_office_edits_fee_over_http(client, svc):
    web_login(client, "TO-01", "Staff@123")
    r1 = route(svc, "R1")
    page = client.get(f"/office/routes/{r1.id}").get_data(as_text=True)
    resp = client.post(f"/office/routes/{r1.id}", data={"csrf_token": csrf(page), "code": "R1",
                                                        "name": "Gulshan", "fee": "22000",
                                                        "is_active": "1"})
    assert resp.status_code == 302
    assert svc.repos.routes.get(r1.id).fee == 22000


def test_tc29_office_sets_late_fee_rule_over_http(client, svc):
    web_login(client, "TO-01", "Staff@123")
    page = client.get("/office/semester").get_data(as_text=True)
    client.post("/office/semester", data={"csrf_token": csrf(page), "mode": "edit",
                                          "name": "Spring 2027", "start_date": "2027-01-11",
                                          "end_date": "2027-05-15", "due_date": "2027-01-20",
                                          "late_fee_type": "flat", "late_fee_amount": "1000",
                                          "late_fee_cap": "0"})
    sem = semester(svc)
    assert sem.late_fee_type == "flat" and sem.late_fee_amount == 1000
    assert svc.fees.late_fee(sem, sem.due_date) == 0
    assert svc.fees.late_fee(sem, date(2027, 1, 21)) == 1000


def test_tc30_office_reconciles_stuck_payment(svc):
    student = new_student(svc)
    payment = pay(svc, student, "R1", TIMEOUT_CAPTURED_CARD)
    assert payment.status == "processing"
    assert svc.payments.reconcile_all() == 1
    assert svc.repos.payments.get(payment.id).status == "paid"


def test_tc31_staff_report_incident(client, svc):
    web_login(client, "BS-01", "Staff@123")
    page = client.get("/staff/report").get_data(as_text=True)
    r = client.post("/staff/report", data={"csrf_token": csrf(page), "bus_id": bus(svc, "R1").id,
                                           "reason": "No pass", "roll_no": "23k-0042",
                                           "description": "Boarded at Stop A"})
    assert r.status_code == 302
    rows = svc.repos.incidents.listing(status="open")
    assert rows[0]["roll_no"] == "23K-0042" and rows[0]["reason"] == "No pass"
