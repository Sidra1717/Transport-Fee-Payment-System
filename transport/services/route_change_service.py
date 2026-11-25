"""Mid-semester route change (constraint B).

Rule we use:
  difference = (new route fee - old route fee) x (days left / days in semester)
  rounded to the nearest Rs 10. "Days left" includes the day of the change.

  * difference > 0 : a payment is created for the difference. The old pass
                     keeps working until that is paid; the moment it is paid
                     the old pass is revoked and a new one is issued.
  * difference = 0 : switched straight away.
  * difference < 0 : switched straight away and a refund for the unused part
                     is queued for the transport office to process.
  * same route, different stop : only the stop is updated, no money involved.
"""
from dataclasses import dataclass
from typing import Optional

from ..database import transaction
from .enrollment_service import EnrollmentError


@dataclass
class ChangeOutcome:
    kind: str                       # stop_only / needs_payment / switched
    payment: object = None
    refund: object = None
    quote: Optional[object] = None


class RouteChangeService:
    def __init__(self, repos, fees, enrollment, payment_service, refund_service, clock):
        self.repos = repos
        self.fees = fees
        self.enrollment = enrollment
        self.payments = payment_service
        self.refunds = refund_service
        self.clock = clock

    def options(self, current_reg, semester):
        """Every other active route with the difference the student would pay/get back."""
        current_route = self.repos.routes.get(current_reg.route_id)
        today = self.clock.today()
        result = []
        for route in self.repos.routes.all(active_only=True):
            quote = self.fees.route_change(current_route.fee, route.fee, semester, today)
            result.append((route, quote, route.id == current_route.id))
        return result

    def request(self, student, semester, route_id, stop_id) -> ChangeOutcome:
        route, stop = self.enrollment.validate_choice(semester, route_id, stop_id)
        regs = self.repos.registrations

        with transaction(self.repos.conn):
            current = regs.active_for(student.id, semester.id)
            if current is None:
                raise EnrollmentError("You don't have an active bus pass to change.")
            if regs.pending_for(student.id, semester.id):
                raise EnrollmentError("You already have a route change waiting for payment. "
                                      "Pay for it or cancel it first.")

            if route.id == current.route_id:
                if stop.id == current.stop_id:
                    raise EnrollmentError("That is already your route and stop.")
                regs.change_stop(current.id, stop.id)
                bus_pass = self.repos.passes.for_registration(current.id)
                if bus_pass:
                    self.repos.passes.change_stop(bus_pass.id, stop.id)
                return ChangeOutcome("stop_only")

            old_route = self.repos.routes.get(current.route_id)
            quote = self.fees.route_change(old_route.fee, route.fee, semester, self.clock.today())
            new_reg = regs.create(student.id, semester.id, route.id, stop.id, self.clock.now(),
                                  replaces_id=current.id)

            if quote.difference > 0:
                payment = self.payments.quote_for(new_reg)
                return ChangeOutcome("needs_payment", payment=payment, quote=quote)

            self.enrollment.activate(new_reg.id)
            refund = None
            if quote.difference < 0:
                target = self._refund_target(student.id, semester.id)
                if target:
                    refund = self.refunds.create_pending(
                        target, -quote.difference,
                        f"Route change {old_route.code} to {route.code}: unused part of fee",
                        created_by=student.id)
            return ChangeOutcome("switched", refund=refund, quote=quote)

    def cancel_pending(self, student, semester):
        regs = self.repos.registrations
        with transaction(self.repos.conn):
            pending = regs.pending_for(student.id, semester.id)
            if pending is None or not pending.is_route_change:
                raise EnrollmentError("There is no route change to cancel.")
            if self.repos.payments.live_for(pending.id):
                raise EnrollmentError("The payment for this change is already being processed.")
            self.enrollment.cancel(pending, "Route change cancelled by student")

    def _refund_target(self, student_id, semester_id):
        """Paid payment with the most money left that can be refunded."""
        best, best_left = None, 0
        for payment in self.repos.payments.paid_for_student(student_id, semester_id):
            left = payment.amount - self.repos.refunds.total_for_payment(payment.id)
            if left > best_left:
                best, best_left = payment, left
        return best
