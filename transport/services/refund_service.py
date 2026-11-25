import secrets

from ..database import transaction
from .payment_gateway import GatewayError


class RefundError(Exception):
    pass


class RefundService:
    """Refunds go through the same idea as payments: we write our record
    first (status 'pending', unique reference), then call the gateway with
    that reference, then mark it completed. Calling process() twice on the
    same refund can never pay out twice."""

    def __init__(self, repos, gateway, enrollment, clock):
        self.repos = repos
        self.gateway = gateway
        self.enrollment = enrollment
        self.clock = clock

    def refundable(self, payment):
        return payment.amount - self.repos.refunds.total_for_payment(payment.id)

    def create_pending(self, payment, amount, reason, created_by):
        amount = min(amount, self.refundable(payment))
        if amount <= 0:
            return None
        reference = f"RF-{self.clock.now():%y%m%d}-{secrets.token_hex(4).upper()}"
        return self.repos.refunds.create(reference, payment.id, amount, reason, created_by,
                                         self.clock.now())

    def process(self, refund_id, staff):
        refund = self.repos.refunds.get(refund_id)
        if refund is None:
            raise RefundError("Refund not found.")
        if refund.status == "completed":
            return refund
        payment = self.repos.payments.get(refund.payment_id)
        try:
            gateway_id = self.gateway.refund(payment.gateway_txn_id, refund.amount, refund.reference)
        except GatewayError as exc:
            raise RefundError(f"Gateway refused the refund: {exc}")
        self.repos.refunds.complete(refund.id, gateway_id, staff.id, self.clock.now())
        return self.repos.refunds.get(refund.id)

    def cancel_and_refund(self, student, semester, staff, reason):
        """Office cancels a student's transport for the semester and refunds everything left."""
        regs = self.repos.registrations
        with transaction(self.repos.conn):
            active = regs.active_for(student.id, semester.id)
            pending = regs.pending_for(student.id, semester.id)
            if active is None and pending is None:
                raise RefundError("This student has no transport registration this semester.")
            if pending and self.repos.payments.live_for(pending.id):
                raise RefundError("A payment is still processing for this student. "
                                  "Check its status first.")
            # Pass is revoked before any money moves, so it stops working right away.
            for reg in (pending, active):
                if reg:
                    self.enrollment.cancel(reg, f"Cancelled by transport office: {reason}")

        total = 0
        for payment in self.repos.payments.paid_for_student(student.id, semester.id):
            for row in self.repos.refunds.listing(status="pending", student_id=student.id):
                if row["payment_id"] == payment.id:
                    total += self.process(row["id"], staff).amount
            refund = self.create_pending(payment, self.refundable(payment), reason, staff.id)
            if refund:
                total += self.process(refund.id, staff).amount
            self.repos.payments.mark_refunded(payment.id)
        return total
