import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret-change-me")
    DATABASE = os.environ.get("DATABASE", str(BASE_DIR / "instance" / "transport.db"))

    # Used to sign bus pass codes so that made-up codes can be spotted.
    PASS_SIGNING_KEY = os.environ.get("PASS_SIGNING_KEY", "dev-only-pass-key")

    # How long a quoted amount stays locked while the student pays (test scenario 8).
    QUOTE_VALID_MINUTES = 15

    # Login throttling (test scenario 7)
    MAX_FAILED_LOGINS = 5          # per roll number / staff id
    MAX_FAILED_LOGINS_PER_IP = 20
    LOCKOUT_MINUTES = 15

    # Mock gateway behaviour
    MOCK_GATEWAY_DELAY = float(os.environ.get("MOCK_GATEWAY_DELAY", "0.4"))   # seconds per charge
    MOCK_SETTLE_SECONDS = int(os.environ.get("MOCK_SETTLE_SECONDS", "20"))    # delay before a timed-out txn is visible
    PAYMENT_NO_RESPONSE_GRACE_MINUTES = 2

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test"
    MOCK_GATEWAY_DELAY = 0.0
    MOCK_SETTLE_SECONDS = 0
