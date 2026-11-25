"""Data access layer.

Every SQL statement the app runs (apart from reports) is in this file.
Services never write SQL themselves; they call these repositories.
"""
import sqlite3

from .models import (BusPass, Bus, Payment, Refund, Registration, Route, Semester,
                     Stop, User)


def iso(value):
    """datetime/date -> ISO string (or None)."""
    return value.isoformat() if value is not None else None


class Repository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def _one(self, sql, params=()):
        return self.conn.execute(sql, params).fetchone()

    def _all(self, sql, params=()):
        return self.conn.execute(sql, params).fetchall()

    def _run(self, sql, params=()):
        return self.conn.execute(sql, params)


class UserRepository(Repository):
    def get(self, user_id):
        return User.from_row(self._one("SELECT * FROM users WHERE id = ?", (user_id,)))

    def by_login_id(self, login_id):
        return User.from_row(self._one("SELECT * FROM users WHERE login_id = ?", (login_id.strip(),)))

    def create(self, login_id, full_name, email, phone, password_hash, role, now):
        cur = self._run(
            "INSERT INTO users (login_id, full_name, email, phone, password_hash, role, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (login_id, full_name, email, phone, password_hash, role, iso(now)))
        return self.get(cur.lastrowid)

    def search_students(self, text="", limit=100):
        like = f"%{text.strip()}%"
        return self._all(
            "SELECT * FROM users WHERE role = 'student' AND (login_id LIKE ? OR full_name LIKE ?)"
            " ORDER BY login_id LIMIT ?", (like, like, limit))


class LoginAttemptRepository(Repository):
    def get(self, key):
        return self._one("SELECT * FROM login_attempts WHERE login_key = ?", (key,))

    def save(self, key, failed_count, last_failed_at, locked_until):
        self._run(
            "INSERT INTO login_attempts (login_key, failed_count, last_failed_at, locked_until)"
            " VALUES (?, ?, ?, ?)"
            " ON CONFLICT(login_key) DO UPDATE SET failed_count = excluded.failed_count,"
            " last_failed_at = excluded.last_failed_at, locked_until = excluded.locked_until",
            (key, failed_count, iso(last_failed_at), iso(locked_until)))

    def clear(self, key):
        self._run("DELETE FROM login_attempts WHERE login_key = ?", (key,))


class SemesterRepository(Repository):
    def current(self):
        return Semester.from_row(self._one("SELECT * FROM semesters WHERE is_current = 1"))

    def get(self, semester_id):
        return Semester.from_row(self._one("SELECT * FROM semesters WHERE id = ?", (semester_id,)))

    def all(self):
        return [Semester.from_row(r) for r in self._all("SELECT * FROM semesters ORDER BY start_date DESC")]

    def create(self, name, start_date, end_date, due_date, late_fee_type, late_fee_amount, late_fee_cap):
        cur = self._run(
            "INSERT INTO semesters (name, start_date, end_date, due_date, late_fee_type,"
            " late_fee_amount, late_fee_cap) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, iso(start_date), iso(end_date), iso(due_date), late_fee_type,
             late_fee_amount, late_fee_cap))
        return self.get(cur.lastrowid)

    def update(self, semester_id, name, start_date, end_date, due_date, late_fee_type,
               late_fee_amount, late_fee_cap):
        self._run(
            "UPDATE semesters SET name = ?, start_date = ?, end_date = ?, due_date = ?,"
            " late_fee_type = ?, late_fee_amount = ?, late_fee_cap = ? WHERE id = ?",
            (name, iso(start_date), iso(end_date), iso(due_date), late_fee_type,
             late_fee_amount, late_fee_cap, semester_id))

    def make_current(self, semester_id):
        self._run("UPDATE semesters SET is_current = CASE WHEN id = ? THEN 1 ELSE 0 END", (semester_id,))


class RouteRepository(Repository):
    def all(self, active_only=False):
        sql = "SELECT * FROM routes"
        if active_only:
            sql += " WHERE is_active = 1"
        return [Route.from_row(r) for r in self._all(sql + " ORDER BY code")]

    def get(self, route_id):
        return Route.from_row(self._one("SELECT * FROM routes WHERE id = ?", (route_id,)))

    def create(self, code, name, fee, now):
        cur = self._run("INSERT INTO routes (code, name, fee, updated_at) VALUES (?, ?, ?, ?)",
                        (code, name, fee, iso(now)))
        return self.get(cur.lastrowid)

    def update(self, route_id, code, name, fee, is_active, now):
        self._run("UPDATE routes SET code = ?, name = ?, fee = ?, is_active = ?, updated_at = ?"
                  " WHERE id = ?", (code, name, fee, int(is_active), iso(now), route_id))

    # stops
    def stops(self, route_id):
        return [Stop.from_row(r) for r in self._all(
            "SELECT * FROM stops WHERE route_id = ? ORDER BY position, id", (route_id,))]

    def get_stop(self, stop_id):
        return Stop.from_row(self._one("SELECT * FROM stops WHERE id = ?", (stop_id,)))

    def add_stop(self, route_id, name, pickup_time, position):
        self._run("INSERT INTO stops (route_id, name, pickup_time, position) VALUES (?, ?, ?, ?)",
                  (route_id, name, pickup_time, position))

    def update_stop(self, stop_id, name, pickup_time, position):
        self._run("UPDATE stops SET name = ?, pickup_time = ?, position = ? WHERE id = ?",
                  (name, pickup_time, position, stop_id))

    def stop_in_use(self, stop_id):
        return self._one("SELECT 1 FROM registrations WHERE stop_id = ? LIMIT 1", (stop_id,)) is not None

    def delete_stop(self, stop_id):
        self._run("DELETE FROM stops WHERE id = ?", (stop_id,))

    # buses
    def buses(self, route_id=None):
        if route_id is None:
            rows = self._all("SELECT * FROM buses ORDER BY bus_no")
        else:
            rows = self._all("SELECT * FROM buses WHERE route_id = ? ORDER BY bus_no", (route_id,))
        return [Bus.from_row(r) for r in rows]

    def get_bus(self, bus_id):
        return Bus.from_row(self._one("SELECT * FROM buses WHERE id = ?", (bus_id,)))

    def add_bus(self, bus_no, route_id, capacity):
        self._run("INSERT INTO buses (bus_no, route_id, capacity) VALUES (?, ?, ?)",
                  (bus_no, route_id, capacity))

    def delete_bus(self, bus_id):
        self._run("DELETE FROM buses WHERE id = ?", (bus_id,))


class RegistrationRepository(Repository):
    def get(self, reg_id):
        return Registration.from_row(self._one("SELECT * FROM registrations WHERE id = ?", (reg_id,)))

    def _with_status(self, student_id, semester_id, status):
        return Registration.from_row(self._one(
            "SELECT * FROM registrations WHERE student_id = ? AND semester_id = ? AND status = ?",
            (student_id, semester_id, status)))

    def active_for(self, student_id, semester_id):
        return self._with_status(student_id, semester_id, "active")

    def pending_for(self, student_id, semester_id):
        return self._with_status(student_id, semester_id, "pending")

    def create(self, student_id, semester_id, route_id, stop_id, now, replaces_id=None):
        cur = self._run(
            "INSERT INTO registrations (student_id, semester_id, route_id, stop_id, status,"
            " replaces_id, created_at) VALUES (?, ?, ?, ?, 'pending', ?, ?)",
            (student_id, semester_id, route_id, stop_id, replaces_id, iso(now)))
        return self.get(cur.lastrowid)

    def change_choice(self, reg_id, route_id, stop_id):
        self._run("UPDATE registrations SET route_id = ?, stop_id = ? WHERE id = ?",
                  (route_id, stop_id, reg_id))

    def change_stop(self, reg_id, stop_id):
        self._run("UPDATE registrations SET stop_id = ? WHERE id = ?", (stop_id, reg_id))

    def activate(self, reg_id, now):
        self._run("UPDATE registrations SET status = 'active', activated_at = ? WHERE id = ?",
                  (iso(now), reg_id))

    def end(self, reg_id, status, now):
        assert status in ("superseded", "cancelled")
        self._run("UPDATE registrations SET status = ?, ended_at = ? WHERE id = ?",
                  (status, iso(now), reg_id))

    def history_for(self, student_id):
        return self._all(
            "SELECT r.*, ro.code AS route_code, ro.name AS route_name, s.name AS stop_name,"
            " se.name AS semester_name FROM registrations r"
            " JOIN routes ro ON ro.id = r.route_id JOIN stops s ON s.id = r.stop_id"
            " JOIN semesters se ON se.id = r.semester_id"
            " WHERE r.student_id = ? ORDER BY r.id DESC", (student_id,))


class PaymentRepository(Repository):
    def get(self, payment_id):
        return Payment.from_row(self._one("SELECT * FROM payments WHERE id = ?", (payment_id,)))

    def by_reference(self, reference):
        return Payment.from_row(self._one("SELECT * FROM payments WHERE reference = ?", (reference,)))

    def create_quote(self, reference, student_id, registration_id, semester_id, purpose,
                     route_fee, late_fee, amount, expires_at, now):
        cur = self._run(
            "INSERT INTO payments (reference, student_id, registration_id, semester_id, purpose,"
            " route_fee, late_fee, amount, status, quote_expires_at, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'quoted', ?, ?)",
            (reference, student_id, registration_id, semester_id, purpose, route_fee, late_fee,
             amount, iso(expires_at), iso(now)))
        return self.get(cur.lastrowid)

    def open_quote_for(self, registration_id):
        return Payment.from_row(self._one(
            "SELECT * FROM payments WHERE registration_id = ? AND status = 'quoted'"
            " ORDER BY id DESC LIMIT 1", (registration_id,)))

    def live_for(self, registration_id):
        """Payment that is processing or paid for this registration, if any."""
        return Payment.from_row(self._one(
            "SELECT * FROM payments WHERE registration_id = ? AND status IN ('processing', 'paid')",
            (registration_id,)))

    def latest_for(self, registration_id):
        return Payment.from_row(self._one(
            "SELECT * FROM payments WHERE registration_id = ? ORDER BY id DESC LIMIT 1",
            (registration_id,)))

    # --- state changes. Each one only fires from the expected previous state,
    # --- so two requests racing each other cannot both succeed.
    def claim_for_processing(self, payment_id, method, paid_from, now) -> bool:
        cur = self._run(
            "UPDATE payments SET status = 'processing', method = ?, paid_from = ?, submitted_at = ?"
            " WHERE id = ? AND status = 'quoted'", (method, paid_from, iso(now), payment_id))
        return cur.rowcount == 1

    def mark_paid(self, payment_id, txn_id, now) -> bool:
        cur = self._run(
            "UPDATE payments SET status = 'paid', gateway_txn_id = ?, paid_at = ?, failure_reason = NULL"
            " WHERE id = ? AND status = 'processing'", (txn_id, iso(now), payment_id))
        return cur.rowcount == 1

    def mark_failed(self, payment_id, reason, txn_id=None) -> bool:
        cur = self._run(
            "UPDATE payments SET status = 'failed', failure_reason = ?, gateway_txn_id = ?"
            " WHERE id = ? AND status = 'processing'", (reason, txn_id, payment_id))
        return cur.rowcount == 1

    def mark_expired(self, payment_id) -> bool:
        cur = self._run("UPDATE payments SET status = 'expired' WHERE id = ? AND status = 'quoted'",
                        (payment_id,))
        return cur.rowcount == 1

    def mark_refunded(self, payment_id) -> bool:
        cur = self._run("UPDATE payments SET status = 'refunded' WHERE id = ? AND status = 'paid'",
                        (payment_id,))
        return cur.rowcount == 1

    def set_verification(self, payment_id, staff_id, note, now, verified):
        self._run("UPDATE payments SET verified_by = ?, verified_at = ?, verify_note = ? WHERE id = ?",
                  (staff_id if verified else None, iso(now) if verified else None, note, payment_id))

    def processing(self):
        return [Payment.from_row(r) for r in self._all(
            "SELECT * FROM payments WHERE status = 'processing' ORDER BY submitted_at")]

    def paid_for_student(self, student_id, semester_id):
        return [Payment.from_row(r) for r in self._all(
            "SELECT * FROM payments WHERE student_id = ? AND semester_id = ? AND status = 'paid'"
            " ORDER BY id", (student_id, semester_id))]

    def history_for(self, student_id):
        return self._all(
            "SELECT p.*, se.name AS semester_name, ro.code AS route_code, ro.name AS route_name"
            " FROM payments p JOIN semesters se ON se.id = p.semester_id"
            " JOIN registrations r ON r.id = p.registration_id JOIN routes ro ON ro.id = r.route_id"
            " WHERE p.student_id = ? AND p.status != 'expired' ORDER BY p.id DESC", (student_id,))

    def search(self, status="", text="", route_id=None, limit=300):
        sql = ("SELECT p.*, u.login_id AS roll_no, u.full_name, ro.code AS route_code,"
               " v.full_name AS verified_by_name"
               " FROM payments p JOIN users u ON u.id = p.student_id"
               " JOIN registrations r ON r.id = p.registration_id JOIN routes ro ON ro.id = r.route_id"
               " LEFT JOIN users v ON v.id = p.verified_by WHERE p.status != 'expired'")
        params = []
        if status:
            sql += " AND p.status = ?"
            params.append(status)
        if text:
            sql += " AND (u.login_id LIKE ? OR u.full_name LIKE ? OR p.reference LIKE ?)"
            params += [f"%{text}%"] * 3
        if route_id:
            sql += " AND r.route_id = ?"
            params.append(route_id)
        sql += " ORDER BY p.id DESC LIMIT ?"
        params.append(limit)
        return self._all(sql, params)


class RefundRepository(Repository):
    def get(self, refund_id):
        return Refund.from_row(self._one("SELECT * FROM refunds WHERE id = ?", (refund_id,)))

    def create(self, reference, payment_id, amount, reason, created_by, now):
        cur = self._run(
            "INSERT INTO refunds (reference, payment_id, amount, reason, status, created_by, created_at)"
            " VALUES (?, ?, ?, ?, 'pending', ?, ?)",
            (reference, payment_id, amount, reason, created_by, iso(now)))
        return self.get(cur.lastrowid)

    def complete(self, refund_id, gateway_refund_id, processed_by, now) -> bool:
        cur = self._run(
            "UPDATE refunds SET status = 'completed', gateway_refund_id = ?, processed_by = ?,"
            " completed_at = ? WHERE id = ? AND status = 'pending'",
            (gateway_refund_id, processed_by, iso(now), refund_id))
        return cur.rowcount == 1

    def total_for_payment(self, payment_id):
        return self._one("SELECT COALESCE(SUM(amount), 0) FROM refunds WHERE payment_id = ?",
                         (payment_id,))[0]

    def listing(self, status=None, student_id=None, limit=200):
        sql = ("SELECT f.*, p.reference AS payment_ref, p.amount AS payment_amount, u.login_id AS roll_no,"
               " u.full_name FROM refunds f JOIN payments p ON p.id = f.payment_id"
               " JOIN users u ON u.id = p.student_id WHERE 1 = 1")
        params = []
        if status:
            sql += " AND f.status = ?"
            params.append(status)
        if student_id:
            sql += " AND p.student_id = ?"
            params.append(student_id)
        sql += " ORDER BY f.id DESC LIMIT ?"
        params.append(limit)
        return self._all(sql, params)


class PassRepository(Repository):
    def by_code(self, code):
        return BusPass.from_row(self._one("SELECT * FROM passes WHERE code = ?", (code,)))

    def for_registration(self, registration_id):
        return BusPass.from_row(self._one("SELECT * FROM passes WHERE registration_id = ?",
                                          (registration_id,)))

    def create(self, code, student_id, registration_id, semester_id, route_id, stop_id,
               valid_until, now):
        self._run(
            "INSERT INTO passes (code, student_id, registration_id, semester_id, route_id, stop_id,"
            " status, issued_at, valid_until) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?)",
            (code, student_id, registration_id, semester_id, route_id, stop_id, iso(now),
             iso(valid_until)))
        return self.by_code(code)

    def revoke(self, pass_id, reason, now):
        self._run("UPDATE passes SET status = 'revoked', revoked_at = ?, revoke_reason = ?"
                  " WHERE id = ? AND status = 'active'", (iso(now), reason, pass_id))

    def change_stop(self, pass_id, stop_id):
        self._run("UPDATE passes SET stop_id = ? WHERE id = ?", (stop_id, pass_id))

    def history_for(self, student_id):
        return self._all(
            "SELECT pa.*, ro.code AS route_code, ro.name AS route_name, se.name AS semester_name"
            " FROM passes pa JOIN routes ro ON ro.id = pa.route_id"
            " JOIN semesters se ON se.id = pa.semester_id WHERE pa.student_id = ? ORDER BY pa.id DESC",
            (student_id,))


class PassCheckRepository(Repository):
    def log(self, staff_id, bus_id, code, result, pass_id, now):
        self._run("INSERT INTO pass_checks (staff_id, bus_id, code, result, pass_id, checked_at)"
                  " VALUES (?, ?, ?, ?, ?, ?)", (staff_id, bus_id, code, result, pass_id, iso(now)))

    def recent_for_staff(self, staff_id, limit=10):
        return self._all(
            "SELECT c.*, u.login_id AS roll_no, u.full_name FROM pass_checks c"
            " LEFT JOIN passes p ON p.id = c.pass_id LEFT JOIN users u ON u.id = p.student_id"
            " WHERE c.staff_id = ? ORDER BY c.id DESC LIMIT ?", (staff_id, limit))


class IncidentRepository(Repository):
    def create(self, reported_by, bus_id, roll_no, pass_code, reason, notes, now):
        self._run("INSERT INTO incidents (reported_by, bus_id, roll_no, pass_code, reason, notes,"
                  " created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                  (reported_by, bus_id, roll_no, pass_code, reason, notes, iso(now)))

    def close(self, incident_id):
        self._run("UPDATE incidents SET status = 'closed' WHERE id = ?", (incident_id,))

    def listing(self, status=None, limit=200):
        sql = ("SELECT i.*, b.bus_no, ro.code AS route_code, u.full_name AS reporter,"
               " s.full_name AS student_name FROM incidents i"
               " JOIN users u ON u.id = i.reported_by LEFT JOIN buses b ON b.id = i.bus_id"
               " LEFT JOIN routes ro ON ro.id = b.route_id"
               " LEFT JOIN users s ON s.login_id = i.roll_no AND s.role = 'student'")
        params = []
        if status:
            sql += " WHERE i.status = ?"
            params.append(status)
        sql += " ORDER BY i.id DESC LIMIT ?"
        params.append(limit)
        return self._all(sql, params)


class Repositories:
    """Bundle of all repositories sharing one connection."""

    def __init__(self, conn):
        self.conn = conn
        self.users = UserRepository(conn)
        self.login_attempts = LoginAttemptRepository(conn)
        self.semesters = SemesterRepository(conn)
        self.routes = RouteRepository(conn)
        self.registrations = RegistrationRepository(conn)
        self.payments = PaymentRepository(conn)
        self.refunds = RefundRepository(conn)
        self.passes = PassRepository(conn)
        self.pass_checks = PassCheckRepository(conn)
        self.incidents = IncidentRepository(conn)
