import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from typing import Optional
from urllib.parse import parse_qs, urlparse

from ..models import BusPass


@dataclass
class PassCheckResult:
    valid: bool
    result: str          # valid / fake / revoked / expired / wrong_route
    title: str
    detail: str
    bus_pass: Optional[BusPass] = None
    student: object = None
    route: object = None
    stop: object = None


class PassService:
    """Issues digital bus passes and checks them on the bus.

    A pass code looks like TP-7KQ2MX9D-H3TA. The last 4 characters are an
    HMAC signature of the middle part, made with a key only the server
    knows. So a code someone types up themselves fails the check straight
    away, before we even look in the database.
    """

    ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # no 0/O/1/I to avoid misreading
    CODE_PATTERN = re.compile(r"^TP-([A-Z2-9]{8})-([A-Z2-9]{4})$")

    def __init__(self, repos, clock, signing_key):
        self.repos = repos
        self.clock = clock
        self.key = signing_key.encode()

    # ---------- codes ----------
    def _signature(self, body):
        digest = hmac.new(self.key, body.encode(), hashlib.sha256).digest()
        return "".join(self.ALPHABET[b % len(self.ALPHABET)] for b in digest[:4])

    def generate_code(self):
        body = "".join(secrets.choice(self.ALPHABET) for _ in range(8))
        return f"TP-{body}-{self._signature(body)}"

    def is_signed_correctly(self, code):
        match = self.CODE_PATTERN.match(code)
        return bool(match) and hmac.compare_digest(self._signature(match.group(1)), match.group(2))

    @staticmethod
    def normalise(raw):
        raw = (raw or "").strip()
        if "code=" in raw:                      # a scanned QR gives the full URL
            values = parse_qs(urlparse(raw).query).get("code")
            if values:
                raw = values[0]
        return re.sub(r"\s+", "", raw).upper()

    # ---------- issue / revoke ----------
    def issue(self, registration) -> BusPass:
        semester = self.repos.semesters.get(registration.semester_id)
        code = self.generate_code()
        while self.repos.passes.by_code(code):      # practically never happens
            code = self.generate_code()
        return self.repos.passes.create(code, registration.student_id, registration.id,
                                        registration.semester_id, registration.route_id,
                                        registration.stop_id, semester.end_date, self.clock.now())

    def revoke_for_registration(self, registration_id, reason):
        bus_pass = self.repos.passes.for_registration(registration_id)
        if bus_pass and bus_pass.status == "active":
            self.repos.passes.revoke(bus_pass.id, reason, self.clock.now())

    # ---------- checking on the bus ----------
    def check(self, raw_code, bus, staff) -> PassCheckResult:
        code = self.normalise(raw_code)
        result = self._evaluate(code, bus)
        self.repos.pass_checks.log(staff.id, bus.id, code or "-", result.result,
                                   result.bus_pass.id if result.bus_pass else None, self.clock.now())
        return result

    def _evaluate(self, code, bus) -> PassCheckResult:
        today = self.clock.today()
        if not self.is_signed_correctly(code):
            return PassCheckResult(False, "fake", "Not a genuine pass",
                                   "This code was not issued by the transport office. "
                                   "It failed the security check.")

        bus_pass = self.repos.passes.by_code(code)
        if bus_pass is None:
            return PassCheckResult(False, "fake", "Pass not found",
                                   "No pass with this code exists in the system.")

        student = self.repos.users.get(bus_pass.student_id)
        route = self.repos.routes.get(bus_pass.route_id)
        stop = self.repos.routes.get_stop(bus_pass.stop_id)
        info = dict(bus_pass=bus_pass, student=student, route=route, stop=stop)

        if bus_pass.status == "revoked":
            # Show the reason only; it already says when ("Route changed to R-03 on 26 Nov 2026.")
            reason = bus_pass.revoke_reason or "Cancelled by the transport office."
            return PassCheckResult(False, "revoked", "Pass cancelled", reason, **info)
        if bus_pass.is_expired(today):
            return PassCheckResult(False, "expired", "Pass expired",
                                   f"It was valid until {bus_pass.valid_until:%d %b %Y}.", **info)
        if bus_pass.route_id != bus.route_id:
            bus_route = self.repos.routes.get(bus.route_id)
            return PassCheckResult(False, "wrong_route", "Wrong route",
                                   f"This pass is for {route.label}. Bus {bus.bus_no} runs on "
                                   f"{bus_route.label}.", **info)
        return PassCheckResult(True, "valid", "Valid pass",
                               f"Boarding stop: {stop.name}", **info)
