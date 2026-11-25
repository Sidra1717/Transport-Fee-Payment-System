"""Payment gateway interface + a mock implementation.

No real money is ever involved. MockPaymentGateway pretends to be the
bank: it keeps its own ledger table and can be made to decline, or to
take the money and then "time out" before replying (constraint A).

Which behaviour you get depends on the test number used, like the test
cards in Stripe/JazzCash sandboxes. See SANDBOX_HELP below.
"""
import re
import secrets
import time
from abc import ABC, abstractmethod
from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from ..database import transaction
from ..repositories import iso


class GatewayTimeout(Exception):
    """No reply from the gateway in time. The money may or may not have moved."""


class GatewayError(Exception):
    pass


@dataclass
class ChargeResult:
    merchant_ref: str
    txn_id: Optional[str]
    status: str               # captured / declined / pending / reversed
    amount: int
    message: str = ""

    @property
    def captured(self):
        return self.status == "captured"


# --------------------------------------------------------------------------
# Payment instruments (polymorphism: the gateway does not care which one it gets)
# --------------------------------------------------------------------------
class PaymentInstrument(ABC):
    method = ""

    @abstractmethod
    def validate(self, today: date) -> list:
        """Return a list of error messages (empty if OK)."""

    @abstractmethod
    def masked(self) -> str:
        """Safe-to-store description, e.g. 'Card **** 4242'."""

    def sandbox_outcome(self) -> str:
        """approve / decline / timeout_captured / timeout_reversed"""
        return "approve"


class CardPayment(PaymentInstrument):
    method = "card"
    SANDBOX = {
        "4000000000000002": "decline",
        "4000000000009995": "timeout_captured",
        "4000000000000119": "timeout_reversed",
    }

    def __init__(self, number, expiry, cvv, holder):
        self.number = re.sub(r"\D", "", number or "")
        self.expiry = (expiry or "").strip()
        self.cvv = (cvv or "").strip()
        self.holder = (holder or "").strip()

    @staticmethod
    def luhn_ok(number):
        total = 0
        for i, ch in enumerate(reversed(number)):
            d = int(ch)
            if i % 2 == 1:
                d *= 2
                if d > 9:
                    d -= 9
            total += d
        return total % 10 == 0

    def validate(self, today):
        errors = []
        if not self.holder:
            errors.append("Enter the name on the card.")
        if len(self.number) != 16 or not self.luhn_ok(self.number):
            errors.append("Card number is not valid.")
        match = re.fullmatch(r"(\d{2})\s*/\s*(\d{2})", self.expiry)
        if not match:
            errors.append("Expiry must be in MM/YY format.")
        else:
            month, year = int(match.group(1)), 2000 + int(match.group(2))
            if not 1 <= month <= 12 or (year, month) < (today.year, today.month):
                errors.append("Card has expired.")
        if not re.fullmatch(r"\d{3}", self.cvv):
            errors.append("CVV must be 3 digits.")
        return errors

    def masked(self):
        return f"Card **** {self.number[-4:]}"

    def sandbox_outcome(self):
        return self.SANDBOX.get(self.number, "approve")


class WalletPayment(PaymentInstrument):
    method = "wallet"
    PROVIDERS = ("JazzCash", "Easypaisa")

    def __init__(self, provider, mobile):
        self.provider = provider
        self.mobile = re.sub(r"\D", "", mobile or "")

    def validate(self, today):
        errors = []
        if self.provider not in self.PROVIDERS:
            errors.append("Choose JazzCash or Easypaisa.")
        if not re.fullmatch(r"03\d{9}", self.mobile):
            errors.append("Mobile number must look like 03XXXXXXXXX.")
        return errors

    def masked(self):
        return f"{self.provider} {self.mobile[:4]}***{self.mobile[-3:]}"

    def sandbox_outcome(self):
        if self.mobile.endswith("9999"):
            return "decline"
        if self.mobile.endswith("0408"):
            return "timeout_captured"
        return "approve"


class RaastPayment(PaymentInstrument):
    method = "raast"

    def __init__(self, bank_name):
        self.bank_name = (bank_name or "").strip()

    def validate(self, today):
        return [] if self.bank_name else ["Select the bank app you paid from."]

    def masked(self):
        return f"Raast via {self.bank_name}"


SANDBOX_HELP = [
    ("4242 4242 4242 4242", "Card approved"),
    ("4000 0000 0000 0002", "Card declined"),
    ("4000 0000 0000 9995", "Bank takes the money, then times out (confirms later)"),
    ("4000 0000 0000 0119", "Bank times out, then reverses the deduction"),
    ("0300 1234567", "Wallet approved (any number)"),
    ("0300 1239999", "Wallet declined - low balance"),
    ("0300 1230408", "Wallet times out after deducting"),
]


# --------------------------------------------------------------------------
class PaymentGateway(ABC):
    @abstractmethod
    def charge(self, merchant_ref: str, amount: int, instrument: PaymentInstrument) -> ChargeResult:
        """Charge once per merchant_ref. May raise GatewayTimeout."""

    @abstractmethod
    def lookup(self, merchant_ref: str) -> Optional[ChargeResult]:
        """Ask the gateway what happened to a charge. None = it never got there."""

    @abstractmethod
    def refund(self, txn_id: str, amount: int, refund_ref: str) -> str:
        """Refund (part of) a captured charge. Returns the gateway refund id."""


class MockPaymentGateway(PaymentGateway):
    def __init__(self, database, clock, delay=0.0, settle_seconds=20):
        self.database = database
        self.clock = clock
        self.delay = delay
        self.settle_seconds = settle_seconds

    def _result(self, row) -> ChargeResult:
        return ChargeResult(row["merchant_ref"], row["txn_id"], row["status"], row["amount"],
                            row["message"] or "")

    def charge(self, merchant_ref, amount, instrument):
        if self.delay:
            time.sleep(self.delay)      # pretend network + bank processing time
        outcome = instrument.sandbox_outcome()
        with closing(self.database.connect()) as conn:
            with transaction(conn):
                row = conn.execute("SELECT * FROM mock_gateway_ledger WHERE merchant_ref = ?",
                                   (merchant_ref,)).fetchone()
                if row is not None:
                    # Same reference sent again -> return what already happened.
                    # This is the gateway-side idempotency that stops double charges.
                    return self._result(row)

                now = self.clock.now()
                txn_id = "MGW" + secrets.token_hex(5).upper()
                status, final, message, visible_after = "captured", None, "Approved", None
                if outcome == "decline":
                    status, message = "declined", "Declined by issuing bank"
                elif outcome == "timeout_captured":
                    status, final, message = "pending", "captured", "Approved"
                    visible_after = now + timedelta(seconds=self.settle_seconds)
                elif outcome == "timeout_reversed":
                    status, final = "pending", "reversed"
                    message = "Deduction reversed by bank"
                    visible_after = now + timedelta(seconds=self.settle_seconds)

                conn.execute(
                    "INSERT INTO mock_gateway_ledger (txn_id, merchant_ref, amount, method, account,"
                    " status, final_status, message, visible_after, created_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (txn_id, merchant_ref, amount, instrument.method, instrument.masked(), status,
                     final, message, iso(visible_after), iso(now)))

        if outcome.startswith("timeout"):
            raise GatewayTimeout(f"No response for {merchant_ref}")
        return ChargeResult(merchant_ref, txn_id, status, amount, message)

    def lookup(self, merchant_ref):
        with closing(self.database.connect()) as conn:
            with transaction(conn):
                row = conn.execute("SELECT * FROM mock_gateway_ledger WHERE merchant_ref = ?",
                                   (merchant_ref,)).fetchone()
                if row is None:
                    return None
                if row["status"] == "pending" and self.clock.now().isoformat() >= row["visible_after"]:
                    conn.execute("UPDATE mock_gateway_ledger SET status = final_status"
                                 " WHERE merchant_ref = ?", (merchant_ref,))
                    row = conn.execute("SELECT * FROM mock_gateway_ledger WHERE merchant_ref = ?",
                                       (merchant_ref,)).fetchone()
                return self._result(row)

    def refund(self, txn_id, amount, refund_ref):
        with closing(self.database.connect()) as conn:
            with transaction(conn):
                done = conn.execute("SELECT refund_id FROM mock_gateway_refunds WHERE refund_ref = ?",
                                    (refund_ref,)).fetchone()
                if done:
                    return done["refund_id"]
                txn = conn.execute("SELECT * FROM mock_gateway_ledger WHERE txn_id = ?",
                                   (txn_id,)).fetchone()
                if txn is None or txn["status"] != "captured":
                    raise GatewayError("Original transaction not found or not captured")
                already = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM mock_gateway_refunds"
                                       " WHERE txn_id = ?", (txn_id,)).fetchone()[0]
                if already + amount > txn["amount"]:
                    raise GatewayError("Refund is more than the amount captured")
                refund_id = "MRF" + secrets.token_hex(5).upper()
                conn.execute("INSERT INTO mock_gateway_refunds (refund_id, refund_ref, txn_id, amount,"
                             " created_at) VALUES (?, ?, ?, ?, ?)",
                             (refund_id, refund_ref, txn_id, amount, iso(self.clock.now())))
                return refund_id

    def ledger_rows(self, merchant_ref):
        """Used by tests to prove only one charge exists."""
        with closing(self.database.connect()) as conn:
            return conn.execute("SELECT * FROM mock_gateway_ledger WHERE merchant_ref = ?",
                                (merchant_ref,)).fetchall()
