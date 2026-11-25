import re
from datetime import timedelta

from werkzeug.security import check_password_hash, generate_password_hash

from ..models import to_datetime

ROLL_NO_PATTERN = re.compile(r"^\d{2}K-\d{4}$")      # e.g. 23K-0412
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^03\d{9}$")

# Used when the roll number doesn't exist so the response takes about as long
# as a real password check (otherwise timing would reveal which ids exist).
_DUMMY_HASH = generate_password_hash("not-a-real-password")


class AuthError(Exception):
    pass


class LoginLocked(AuthError):
    pass


class SignupError(Exception):
    def __init__(self, errors: dict):
        super().__init__("Sign up failed")
        self.errors = errors


class LoginThrottle:
    """Counts failed logins for a key and locks it for a while after too many."""

    def __init__(self, attempts_repo, clock, max_failures, lock_minutes):
        self.repo = attempts_repo
        self.clock = clock
        self.max_failures = max_failures
        self.lock_for = timedelta(minutes=lock_minutes)

    def is_locked(self, key) -> bool:
        row = self.repo.get(key)
        locked_until = to_datetime(row["locked_until"]) if row else None
        return locked_until is not None and self.clock.now() < locked_until

    def record_failure(self, key):
        now = self.clock.now()
        row = self.repo.get(key)
        count = 0
        if row and row["last_failed_at"] and now - to_datetime(row["last_failed_at"]) < self.lock_for:
            count = row["failed_count"]
        count += 1
        locked_until = None
        if count >= self.max_failures:
            locked_until, count = now + self.lock_for, 0
        self.repo.save(key, count, now, locked_until)

    def reset(self, key):
        self.repo.clear(key)


class AuthService:
    BAD_LOGIN = "Roll number / staff ID or password is incorrect."
    LOCKED = "Too many failed attempts. Please wait 15 minutes and try again."

    def __init__(self, repos, clock, config):
        self.users = repos.users
        self.clock = clock
        self.by_account = LoginThrottle(repos.login_attempts, clock,
                                        config["MAX_FAILED_LOGINS"], config["LOCKOUT_MINUTES"])
        self.by_ip = LoginThrottle(repos.login_attempts, clock,
                                   config["MAX_FAILED_LOGINS_PER_IP"], config["LOCKOUT_MINUTES"])

    def login(self, login_id, password, ip="local"):
        login_id = (login_id or "").strip().upper()
        account_key, ip_key = f"id:{login_id}", f"ip:{ip}"

        # Same message whether or not the roll number exists.
        if self.by_account.is_locked(account_key) or self.by_ip.is_locked(ip_key):
            raise LoginLocked(self.LOCKED)

        user = self.users.by_login_id(login_id) if login_id else None
        hash_to_check = user.password_hash if user else _DUMMY_HASH
        password_ok = check_password_hash(hash_to_check, password or "")

        if user is None or not password_ok or not user.is_active:
            self.by_account.record_failure(account_key)
            self.by_ip.record_failure(ip_key)
            raise AuthError(self.BAD_LOGIN)

        self.by_account.reset(account_key)
        return user

    def register_student(self, roll_no, full_name, email, phone, password, confirm):
        roll_no = (roll_no or "").strip().upper()
        full_name = " ".join((full_name or "").split())
        email = (email or "").strip().lower()
        phone = re.sub(r"[\s-]", "", phone or "")
        errors = {}

        if not ROLL_NO_PATTERN.match(roll_no):
            errors["roll_no"] = "Use your FAST roll number, e.g. 23K-0412."
        elif self.users.by_login_id(roll_no):
            errors["roll_no"] = "This roll number is already registered. Try logging in."
        if len(full_name) < 3:
            errors["full_name"] = "Enter your full name."
        if not EMAIL_PATTERN.match(email):
            errors["email"] = "Enter a valid email address."
        if not PHONE_PATTERN.match(phone):
            errors["phone"] = "Mobile number must be 11 digits starting with 03."
        if len(password or "") < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
            errors["password"] = "At least 8 characters, with letters and numbers."
        elif password != confirm:
            errors["confirm"] = "Passwords do not match."
        if errors:
            raise SignupError(errors)

        return self.users.create(roll_no, full_name, email, phone,
                                 generate_password_hash(password), "student", self.clock.now())

    def create_staff(self, login_id, full_name, role, password, email=None, phone=None):
        return self.users.create(login_id.upper(), full_name, email, phone,
                                 generate_password_hash(password), role, self.clock.now())
