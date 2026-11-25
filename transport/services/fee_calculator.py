from dataclasses import dataclass
from datetime import date

from ..models import Semester


@dataclass
class FeeBreakdown:
    route_fee: int
    late_fee: int
    days_late: int

    @property
    def total(self):
        return self.route_fee + self.late_fee


@dataclass
class RouteChangeQuote:
    old_fee: int
    new_fee: int
    remaining_days: int
    total_days: int
    difference: int          # > 0 student pays, < 0 student gets refund

    @property
    def full_difference(self):
        return self.new_fee - self.old_fee


class FeeCalculator:
    """All money calculations in one place.

    Late fee rule is set by the office per semester:
      none    - nothing extra
      flat    - fixed amount once the due date has passed
      per_day - amount x days late, optionally capped

    Route change rule (constraint B): the student pays (or gets back) the
    difference between the two routes' fees, but only for the part of the
    semester that is left, rounded to the nearest Rs 10.
    """

    ROUND_TO = 10

    def late_fee(self, semester: Semester, on_day: date) -> int:
        days = semester.days_late(on_day)
        if days == 0 or semester.late_fee_type == "none":
            return 0
        if semester.late_fee_type == "flat":
            return semester.late_fee_amount
        if semester.late_fee_type == "per_day":
            amount = semester.late_fee_amount * days
            if semester.late_fee_cap:
                amount = min(amount, semester.late_fee_cap)
            return amount
        raise ValueError(f"Unknown late fee type {semester.late_fee_type!r}")

    def semester_fee(self, route_fee: int, semester: Semester, on_day: date) -> FeeBreakdown:
        return FeeBreakdown(route_fee=route_fee,
                            late_fee=self.late_fee(semester, on_day),
                            days_late=semester.days_late(on_day))

    def route_change(self, old_fee: int, new_fee: int, semester: Semester,
                     on_day: date) -> RouteChangeQuote:
        remaining = semester.remaining_days(on_day)
        total = semester.total_days
        raw = (new_fee - old_fee) * remaining / total
        rounded = int(round(raw / self.ROUND_TO)) * self.ROUND_TO
        return RouteChangeQuote(old_fee, new_fee, remaining, total, rounded)
