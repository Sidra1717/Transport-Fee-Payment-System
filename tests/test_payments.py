"""Payment tests - scenarios 1, 2, 3, 4 and 8 from the assignment."""
import threading
from contextlib import closing
from datetime import datetime

from transport.services import Services
from transport.services.payment_gateway import MockPaymentGateway
from transport.services.payment_service import PaymentError, QuoteExpired

from conftest import (DECLINE_CARD, GOOD_CARD, TIMEOUT_CAPTURED_CARD,
                      TIMEOUT_REVERSED_CARD, active_pass, card, csrf,
                      new_student, pay, register, route, semester, web_login)


def test_tc01_pay_before_due_date(svc):
    """Scenario 1: payment recorded, receipt data present, pass becomes active."""
    student = new_student(svc)
    payment = pay(svc, student, "R1")

    assert payment.status == "paid"
    assert payment.amount == 20000 and payment.late_fee == 0
    assert payment.gateway_txn_id and payment.paid_at
    assert active_pass(svc, student).status == "active"


def test_tc01b_receipt_page(client, svc):
    student = new_student(svc)
    payment = pay(svc, student, "R1")
    web_login(client, student.login_id, "Secret123")
    page = client.get(f"/student/payments/{payment.reference}/receipt").get_data(as_text=True)
    assert payment.reference in page and "Rs 20,000" in page and "PAID" in page


def test_tc02_pay_after_due_date_per_day(svc, clock):
    """Scenario 2: 6 days late x Rs 100 = Rs 600 late fee."""
    clock.set(datetime(2027, 1, 31, 10, 0))
    student = new_student(svc)
    payment = pay(svc, student, "R1")
    assert payment.late_fee == 600
    assert payment.amount == 20600


def test_tc02b_late_fee_cap_and_flat_rule(svc, clock):
    sem = semester(svc)
    clock.set(datetime(2027, 3, 30, 10, 0))                     # 64 days late
    assert svc.fees.late_fee(sem, clock.today()) == 2000        # capped
    svc.repos.semesters.update(sem.id, sem.name, sem.start_date, sem.end_date, sem.due_date,
                               "flat", 1500, 0)
    assert svc.fees.late_fee(semester(svc), clock.today()) == 1500
    clock.set(datetime(2027, 1, 25, 23, 0))                     # on the due date itself
    assert svc.fees.late_fee(semester(svc), clock.today()) == 0


def test_tc03_timeout_after_deduction_then_confirmed(svc, app):
    """Scenario 3: gateway takes the money and times out. Not paid until confirmed; never double charged."""
    student = new_student(svc)
    payment = pay(svc, student, "R1", TIMEOUT_CAPTURED_CARD)
    assert payment.status == "processing"
    assert active_pass(svc, student) is None                    # not marked paid yet

    # student tries again - same reference is still live, no new charge possible
    reg = svc.repos.registrations.pending_for(student.id, semester(svc).id)
    again = svc.payments.quote_for(reg)
    assert again.reference == payment.reference and again.status == "processing"
    svc.payments.submit(payment.reference, student.id, card(GOOD_CARD))

    final = svc.payments.reconcile(svc.repos.payments.get(payment.id))
    assert final.status == "paid"
    assert len(app.extensions["gateway"].ledger_rows(payment.reference)) == 1
    assert active_pass(svc, student).status == "active"


def test_tc03b_timeout_then_reversed(svc, app):
    """Scenario 3 (other branch): bank reverses -> payment failed, no pass, student can pay again."""
    student = new_student(svc)
    payment = pay(svc, student, "R1", TIMEOUT_REVERSED_CARD)
    assert payment.status == "processing"
    final = svc.payments.reconcile(payment)
    assert final.status == "failed"
    assert "reversed" in final.failure_reason.lower()
    assert active_pass(svc, student) is None

    reg = svc.repos.registrations.pending_for(student.id, semester(svc).id)
    retry = svc.payments.quote_for(reg)
    assert retry.reference != payment.reference
    assert svc.payments.submit(retry.reference, student.id, card()).status == "paid"


def test_tc03c_request_never_reached_gateway(svc, clock):
    """If the gateway has no record at all after the grace period, it's marked failed - nothing was taken."""
    student = new_student(svc)
    reg = register(svc, student)
    quote = svc.payments.quote_for(reg)
    svc.repos.payments.claim_for_processing(quote.id, "card", "Card **** 4242", clock.now())

    assert svc.payments.reconcile(svc.repos.payments.get(quote.id)).status == "processing"
    clock.advance(minutes=3)
    assert svc.payments.reconcile(svc.repos.payments.get(quote.id)).status == "failed"


def test_tc04_double_click_sequential(svc, app):
    """Scenario 4: second submit of the same payment does nothing."""
    student = new_student(svc)
    reg = register(svc, student)
    quote = svc.payments.quote_for(reg)
    first = svc.payments.submit(quote.reference, student.id, card())
    second = svc.payments.submit(quote.reference, student.id, card())
    assert first.status == second.status == "paid"
    assert len(app.extensions["gateway"].ledger_rows(quote.reference)) == 1


def test_tc04b_double_click_concurrent(app, svc, clock):
    """Scenario 4: two requests at the same moment - only one reaches the gateway."""
    student = new_student(svc)
    quote = svc.payments.quote_for(register(svc, student))
    slow_gateway = MockPaymentGateway(app.extensions["db"], clock, delay=0.3)
    results, start = [], threading.Barrier(5)

    def click():
        with closing(app.extensions["db"].connect()) as conn:
            s = Services(conn, clock, slow_gateway, app.config)
            start.wait()
            results.append(s.payments.submit(quote.reference, student.id, card()).status)

    threads = [threading.Thread(target=click) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(slow_gateway.ledger_rows(quote.reference)) == 1
    assert svc.repos.payments.get(quote.id).status == "paid"
    paid = [p for p in svc.repos.payments.history_for(student.id) if p["status"] == "paid"]
    assert len(paid) == 1


def test_tc04c_double_post_over_http(client, svc, app):
    student = new_student(svc)
    register(svc, student)
    web_login(client, student.login_id, "Secret123")
    page = client.get("/student/pay").get_data(as_text=True)
    ref = svc.repos.payments.open_quote_for(
        svc.repos.registrations.pending_for(student.id, semester(svc).id).id).reference
    form = {"csrf_token": csrf(page), "method": "card", "card_number": GOOD_CARD,
            "expiry": "12/30", "cvv": "123", "holder": "T"}
    r1 = client.post(f"/student/pay/{ref}", data=form)
    r2 = client.post(f"/student/pay/{ref}", data=form)
    assert r1.status_code == r2.status_code == 302
    assert len(app.extensions["gateway"].ledger_rows(ref)) == 1


def test_tc08_fee_changed_while_paying(svc, clock):
    """Scenario 8: office raises the fee after the student opened the pay page.
    Rule: the quoted amount is held for 15 minutes, then a new quote uses the new fee."""
    student = new_student(svc)
    reg = register(svc, student, "R1")
    quote = svc.payments.quote_for(reg)
    r1 = route(svc, "R1")
    svc.repos.routes.update(r1.id, r1.code, r1.name, 25000, True, clock.now())

    clock.advance(minutes=5)
    assert svc.payments.quote_for(reg).reference == quote.reference   # same quote, same amount
    paid = svc.payments.submit(quote.reference, student.id, card())
    assert paid.amount == 20000 and paid.status == "paid"


def test_tc08b_expired_quote_gets_new_fee(svc, clock):
    student = new_student(svc)
    reg = register(svc, student, "R1")
    old = svc.payments.quote_for(reg)
    r1 = route(svc, "R1")
    svc.repos.routes.update(r1.id, r1.code, r1.name, 25000, True, clock.now())

    clock.advance(minutes=16)
    try:
        svc.payments.submit(old.reference, student.id, card())
        assert False, "expired quote should not be payable"
    except QuoteExpired:
        pass
    new = svc.payments.quote_for(reg)
    assert new.reference != old.reference and new.amount == 25000


def test_tc18_declined_card(svc):
    student = new_student(svc)
    payment = pay(svc, student, "R1", DECLINE_CARD)
    assert payment.status == "failed"
    assert active_pass(svc, student) is None


def test_tc19_invalid_card_details_rejected_before_gateway(svc, app):
    student = new_student(svc)
    quote = svc.payments.quote_for(register(svc, student))
    try:
        svc.payments.submit(quote.reference, student.id, card("4242424242424241"))  # bad Luhn
        assert False
    except PaymentError as exc:
        assert "Card number" in str(exc)
    assert svc.repos.payments.get(quote.id).status == "quoted"
    assert app.extensions["gateway"].ledger_rows(quote.reference) == []


def test_tc20_cannot_pay_someone_elses_payment(svc):
    a = new_student(svc, "23K-0001")
    b = new_student(svc, "23K-0002")
    quote = svc.payments.quote_for(register(svc, a))
    try:
        svc.payments.submit(quote.reference, b.id, card())
        assert False
    except PaymentError:
        pass
