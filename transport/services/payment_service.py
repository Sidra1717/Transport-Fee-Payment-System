"""Payments, including the handling of constraint A.

How double charges and false "paid" states are prevented:

1. When the student opens the pay page we create a *quote*: a payments row
   with status 'quoted', a unique reference and a fixed amount. Refreshing
   the page reuses the same quote.
2. On "Pay" we move the row quoted -> processing with a conditional UPDATE.
   Only one request can win that update; a second click finds the row is no
   longer 'quoted' and is just shown the status page.
3. A partial unique index (ux_one_live_payment) means the database itself
   refuses a second processing/paid payment for the same registration.
4. The reference is sent to the gateway as an idempotency key, so even if
   the same charge reached it twice it would only debit once.
5. If the gateway times out we do NOT mark anything as paid or failed. The
   payment stays 'processing' and reconcile() asks the gateway later what
   really happened. Only a confirmed 'captured' answer marks it paid.
"""
import secrets
import sqlite3
from datetime import timedelta

from ..database import transaction
from .payment_gateway import GatewayError, GatewayTimeout


class PaymentError(Exception):
    pass


class QuoteExpired(PaymentError):
    pass


class PaymentService:
    def __init__(self, repos, gateway, fees, enrollment, clock, config):
        self.repos = repos
        self.gateway = gateway
        self.fees = fees
        self.enrollment = enrollment
        self.clock = clock
        self.quote_minutes = config["QUOTE_VALID_MINUTES"]
        self.no_response_grace = timedelta(minutes=config["PAYMENT_NO_RESPONSE_GRACE_MINUTES"])

    def _new_reference(self):
        return f"TF-{self.clock.now():%y%m%d}-{secrets.token_hex(4).upper()}"

    # ------------------------------------------------------------------ quote
    def price(self, registration, semester):
        """(base amount, late fee) for a registration as of today."""
        today = self.clock.today()
        routes = self.repos.routes
        if registration.is_route_change:
            old = self.repos.registrations.get(registration.replaces_id)
            change = self.fees.route_change(routes.get(old.route_id).fee,
                                            routes.get(registration.route_id).fee, semester, today)
            return change.difference, 0
        breakdown = self.fees.semester_fee(routes.get(registration.route_id).fee, semester, today)
        return breakdown.route_fee, breakdown.late_fee

    def quote_for(self, registration):
        """Return the payment the student should be looking at for this registration."""
        payments = self.repos.payments
        now = self.clock.now()
        with transaction(self.repos.conn):
            live = payments.live_for(registration.id)
            if live:
                return live
            quote = payments.open_quote_for(registration.id)
            if quote and not quote.quote_expired(now):
                return quote
            if quote:
                payments.mark_expired(quote.id)

            semester = self.repos.semesters.get(registration.semester_id)
            base, late = self.price(registration, semester)
            if base + late <= 0:
                raise PaymentError("There is nothing to pay for this registration.")
            purpose = "route_change" if registration.is_route_change else "semester_fee"
            return payments.create_quote(self._new_reference(), registration.student_id,
                                         registration.id, registration.semester_id, purpose,
                                         base, late, base + late,
                                         now + timedelta(minutes=self.quote_minutes), now)

    # ----------------------------------------------------------------- submit
    def submit(self, reference, student_id, instrument):
        payments = self.repos.payments
        payment = payments.by_reference(reference)
        if payment is None or payment.student_id != student_id:
            raise PaymentError("Payment not found.")
        if payment.status != "quoted":
            return payment                      # double click / back button: nothing to do

        now = self.clock.now()
        if payment.quote_expired(now):
            payments.mark_expired(payment.id)
            raise QuoteExpired("This payment page timed out. Please check the amount again and pay.")

        errors = instrument.validate(now.date())
        if errors:
            raise PaymentError(" ".join(errors))

        try:
            claimed = payments.claim_for_processing(payment.id, instrument.method,
                                                    instrument.masked(), now)
        except sqlite3.IntegrityError:
            # another payment for the same registration is already processing / paid
            payments.mark_expired(payment.id)
            raise PaymentError("A payment for this registration is already in progress or done.")
        if not claimed:
            return payments.get(payment.id)     # lost the race to a parallel click

        try:
            result = self.gateway.charge(payment.reference, payment.amount, instrument)
        except (GatewayTimeout, GatewayError):
            # We don't know if money moved. Leave it 'processing' and reconcile later.
            return payments.get(payment.id)

        self._apply(payment.id, result)
        return payments.get(payment.id)

    def _apply(self, payment_id, result):
        if result.status == "captured":
            self._mark_paid(payment_id, result.txn_id)
        elif result.status in ("declined", "reversed"):
            self.repos.payments.mark_failed(payment_id, result.message or "Declined", result.txn_id)
        # 'pending' -> still waiting for the bank, nothing to do yet

    def _mark_paid(self, payment_id, txn_id):
        with transaction(self.repos.conn):
            if not self.repos.payments.mark_paid(payment_id, txn_id, self.clock.now()):
                return                          # someone else already confirmed it
            payment = self.repos.payments.get(payment_id)
            self.enrollment.activate(payment.registration_id)

    # -------------------------------------------------------------- reconcile
    def reconcile(self, payment):
        """Ask the gateway about a payment stuck in 'processing'."""
        if payment.status != "processing":
            return payment
        result = self.gateway.lookup(payment.reference)
        if result is None:
            if self.clock.now() - payment.submitted_at >= self.no_response_grace:
                self.repos.payments.mark_failed(
                    payment.id, "The payment never reached the bank. No money was deducted.")
        else:
            self._apply(payment.id, result)
        return self.repos.payments.get(payment.id)

    def reconcile_all(self):
        changed = 0
        for payment in self.repos.payments.processing():
            if self.reconcile(payment).status != "processing":
                changed += 1
        return changed

    # ----------------------------------------------------------------- office
    def verify(self, payment_id, staff):
        """Office check that a paid payment matches the gateway's record."""
        payment = self.repos.payments.get(payment_id)
        if payment is None or payment.status not in ("paid", "refunded"):
            raise PaymentError("Only completed payments can be verified.")
        record = self.gateway.lookup(payment.reference)
        now = self.clock.now()
        if record and record.captured and record.amount == payment.amount \
                and record.txn_id == payment.gateway_txn_id:
            self.repos.payments.set_verification(payment.id, staff.id,
                                                 f"Matches gateway txn {record.txn_id}", now, True)
            return True
        note = "Gateway record missing" if record is None else \
            f"Mismatch: gateway says {record.status}, Rs {record.amount:,}"
        self.repos.payments.set_verification(payment.id, staff.id, note, now, False)
        return False
