"""Domain classes.

Each class maps to one table and knows how to build itself from a
database row (from_row). Business rules that only need the object's own
data live here as methods (e.g. Semester.days_late).
"""
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional


def to_date(value) -> Optional[date]:
    return date.fromisoformat(value) if value else None


def to_datetime(value) -> Optional[datetime]:
    return datetime.fromisoformat(value) if value else None


# --------------------------------------------------------------------------
# Users  (inheritance: Student / OfficeStaff / BusStaff are all Users)
# --------------------------------------------------------------------------
class User:
    role = "user"
    role_label = "User"
    home_endpoint = "auth.login"

    def __init__(self, id, login_id, full_name, email, phone, password_hash,
                 is_active=True, created_at=None):
        self.id = id
        self.login_id = login_id
        self.full_name = full_name
        self.email = email
        self.phone = phone
        self.password_hash = password_hash
        self.is_active = bool(is_active)
        self.created_at = created_at

    @staticmethod
    def from_row(row):
        if row is None:
            return None
        cls = USER_TYPES.get(row["role"], User)
        return cls(row["id"], row["login_id"], row["full_name"], row["email"],
                   row["phone"], row["password_hash"], row["is_active"],
                   row["created_at"])

    @property
    def first_name(self):
        return self.full_name.split()[0] if self.full_name else self.login_id

    def has_role(self, *roles):
        return self.role in roles

    def __repr__(self):
        return f"<{type(self).__name__} {self.login_id}>"


class Student(User):
    role = "student"
    role_label = "Student"
    home_endpoint = "student.dashboard"

    @property
    def roll_no(self):
        return self.login_id


class OfficeStaff(User):
    role = "office"
    role_label = "Transport office"
    home_endpoint = "office.dashboard"


class BusStaff(User):
    role = "bus_staff"
    role_label = "Bus staff"
    home_endpoint = "staff.check"


USER_TYPES = {"student": Student, "office": OfficeStaff, "bus_staff": BusStaff}


# --------------------------------------------------------------------------
@dataclass
class Semester:
    id: int
    name: str
    start_date: date
    end_date: date
    due_date: date
    late_fee_type: str
    late_fee_amount: int
    late_fee_cap: int
    is_current: bool

    @classmethod
    def from_row(cls, row):
        if row is None:
            return None
        return cls(row["id"], row["name"], to_date(row["start_date"]), to_date(row["end_date"]),
                   to_date(row["due_date"]), row["late_fee_type"], row["late_fee_amount"],
                   row["late_fee_cap"], bool(row["is_current"]))

    def days_late(self, on_day: date) -> int:
        return max(0, (on_day - self.due_date).days)

    def has_ended(self, on_day: date) -> bool:
        return on_day > self.end_date

    @property
    def total_days(self) -> int:
        return (self.end_date - self.start_date).days + 1

    def remaining_days(self, on_day: date) -> int:
        if on_day <= self.start_date:
            return self.total_days
        if on_day > self.end_date:
            return 0
        return (self.end_date - on_day).days + 1

    def late_fee_rule_text(self) -> str:
        if self.late_fee_type == "flat" and self.late_fee_amount:
            return f"Rs {self.late_fee_amount:,} once, if paid after the due date"
        if self.late_fee_type == "per_day" and self.late_fee_amount:
            text = f"Rs {self.late_fee_amount:,} per day after the due date"
            if self.late_fee_cap:
                text += f" (max Rs {self.late_fee_cap:,})"
            return text
        return "No late fee"


@dataclass
class Route:
    id: int
    code: str
    name: str
    fee: int
    is_active: bool
    updated_at: Optional[str] = None

    @classmethod
    def from_row(cls, row):
        if row is None:
            return None
        return cls(row["id"], row["code"], row["name"], row["fee"], bool(row["is_active"]),
                   row["updated_at"])

    @property
    def label(self):
        return f"{self.code} - {self.name}"


@dataclass
class Stop:
    id: int
    route_id: int
    name: str
    pickup_time: Optional[str]
    position: int

    @classmethod
    def from_row(cls, row):
        if row is None:
            return None
        return cls(row["id"], row["route_id"], row["name"], row["pickup_time"], row["position"])


@dataclass
class Bus:
    id: int
    bus_no: str
    route_id: int
    capacity: int

    @classmethod
    def from_row(cls, row):
        if row is None:
            return None
        return cls(row["id"], row["bus_no"], row["route_id"], row["capacity"])


@dataclass
class Registration:
    id: int
    student_id: int
    semester_id: int
    route_id: int
    stop_id: int
    status: str
    replaces_id: Optional[int]
    created_at: str
    activated_at: Optional[str]
    ended_at: Optional[str]

    @classmethod
    def from_row(cls, row):
        if row is None:
            return None
        return cls(row["id"], row["student_id"], row["semester_id"], row["route_id"],
                   row["stop_id"], row["status"], row["replaces_id"], row["created_at"],
                   row["activated_at"], row["ended_at"])

    @property
    def is_route_change(self):
        return self.replaces_id is not None


@dataclass
class Payment:
    id: int
    reference: str
    student_id: int
    registration_id: int
    semester_id: int
    purpose: str
    route_fee: int
    late_fee: int
    amount: int
    method: Optional[str]
    paid_from: Optional[str]
    status: str
    gateway_txn_id: Optional[str]
    failure_reason: Optional[str]
    quote_expires_at: datetime
    created_at: datetime
    submitted_at: Optional[datetime]
    paid_at: Optional[datetime]
    verified_by: Optional[int]
    verified_at: Optional[str]
    verify_note: Optional[str]

    STATUS_LABELS = {
        "quoted": "Awaiting payment",
        "processing": "Confirming with bank",
        "paid": "Paid",
        "failed": "Failed",
        "expired": "Expired",
        "refunded": "Refunded",
    }
    PURPOSE_LABELS = {"semester_fee": "Semester transport fee", "route_change": "Route change difference"}
    METHOD_LABELS = {"card": "Debit/credit card", "wallet": "Mobile wallet", "raast": "Raast QR"}

    @classmethod
    def from_row(cls, row):
        if row is None:
            return None
        return cls(row["id"], row["reference"], row["student_id"], row["registration_id"],
                   row["semester_id"], row["purpose"], row["route_fee"], row["late_fee"],
                   row["amount"], row["method"], row["paid_from"], row["status"],
                   row["gateway_txn_id"], row["failure_reason"],
                   to_datetime(row["quote_expires_at"]), to_datetime(row["created_at"]),
                   to_datetime(row["submitted_at"]), to_datetime(row["paid_at"]),
                   row["verified_by"], row["verified_at"], row["verify_note"])

    def quote_expired(self, now: datetime) -> bool:
        return self.status == "quoted" and now >= self.quote_expires_at

    @property
    def status_label(self):
        return self.STATUS_LABELS.get(self.status, self.status)

    @property
    def purpose_label(self):
        return self.PURPOSE_LABELS.get(self.purpose, self.purpose)

    @property
    def method_label(self):
        return self.METHOD_LABELS.get(self.method, self.method or "-")

    @property
    def is_paid(self):
        return self.status == "paid"


@dataclass
class BusPass:
    id: int
    code: str
    student_id: int
    registration_id: int
    semester_id: int
    route_id: int
    stop_id: int
    status: str
    issued_at: str
    valid_until: date
    revoked_at: Optional[str]
    revoke_reason: Optional[str]

    @classmethod
    def from_row(cls, row):
        if row is None:
            return None
        return cls(row["id"], row["code"], row["student_id"], row["registration_id"],
                   row["semester_id"], row["route_id"], row["stop_id"], row["status"],
                   row["issued_at"], to_date(row["valid_until"]), row["revoked_at"],
                   row["revoke_reason"])

    def is_expired(self, today: date) -> bool:
        return today > self.valid_until

    def is_usable(self, today: date) -> bool:
        return self.status == "active" and not self.is_expired(today)


@dataclass
class Refund:
    id: int
    reference: str
    payment_id: int
    amount: int
    reason: str
    status: str
    gateway_refund_id: Optional[str]
    created_by: Optional[int]
    processed_by: Optional[int]
    created_at: str
    completed_at: Optional[str]

    @classmethod
    def from_row(cls, row):
        if row is None:
            return None
        return cls(row["id"], row["reference"], row["payment_id"], row["amount"], row["reason"],
                   row["status"], row["gateway_refund_id"], row["created_by"],
                   row["processed_by"], row["created_at"], row["completed_at"])
