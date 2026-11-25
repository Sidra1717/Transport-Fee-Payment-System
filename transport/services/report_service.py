class ReportService:
    """Read-only queries for the office dashboard and reports."""

    def __init__(self, conn, fees, clock):
        self.conn = conn
        self.fees = fees
        self.clock = clock

    def _all(self, sql, params=()):
        return self.conn.execute(sql, params).fetchall()

    def _value(self, sql, params=()):
        return self.conn.execute(sql, params).fetchone()[0]

    def collection_by_route(self, semester_id):
        rows = self._all(
            """
            SELECT ro.id, ro.code, ro.name, ro.fee, ro.is_active,
              (SELECT COUNT(*) FROM registrations r
                 WHERE r.route_id = ro.id AND r.semester_id = :s AND r.status = 'active') AS paid_count,
              (SELECT COUNT(*) FROM registrations r
                 WHERE r.route_id = ro.id AND r.semester_id = :s AND r.status = 'pending'
                   AND r.replaces_id IS NULL) AS unpaid_count,
              (SELECT COALESCE(SUM(p.amount), 0) FROM payments p
                 JOIN registrations r ON r.id = p.registration_id
                 WHERE r.route_id = ro.id AND p.semester_id = :s
                   AND p.status IN ('paid', 'refunded')) AS collected,
              (SELECT COALESCE(SUM(p.late_fee), 0) FROM payments p
                 JOIN registrations r ON r.id = p.registration_id
                 WHERE r.route_id = ro.id AND p.semester_id = :s
                   AND p.status IN ('paid', 'refunded')) AS late_fees,
              (SELECT COALESCE(SUM(f.amount), 0) FROM refunds f
                 JOIN payments p ON p.id = f.payment_id
                 JOIN registrations r ON r.id = p.registration_id
                 WHERE r.route_id = ro.id AND p.semester_id = :s AND f.status = 'completed') AS refunded
            FROM routes ro ORDER BY ro.code
            """, {"s": semester_id})
        result = []
        for row in rows:
            item = dict(row)
            item["net"] = item["collected"] - item["refunded"]
            registered = item["paid_count"] + item["unpaid_count"]
            item["paid_pct"] = round(100 * item["paid_count"] / registered) if registered else 0
            result.append(item)
        return result

    def roster(self, route_id, semester_id):
        paid = self._all(
            """
            SELECT u.id AS student_id, u.login_id AS roll_no, u.full_name, u.phone, s.name AS stop_name,
                   pa.code AS pass_code,
                   (SELECT MAX(p.paid_at) FROM payments p WHERE p.registration_id = r.id
                      AND p.status = 'paid') AS paid_at
            FROM registrations r JOIN users u ON u.id = r.student_id JOIN stops s ON s.id = r.stop_id
            LEFT JOIN passes pa ON pa.registration_id = r.id
            WHERE r.route_id = ? AND r.semester_id = ? AND r.status = 'active'
            ORDER BY s.position, u.login_id
            """, (route_id, semester_id))
        unpaid = self._all(
            """
            SELECT u.id AS student_id, u.login_id AS roll_no, u.full_name, u.phone, s.name AS stop_name,
                   r.created_at, r.replaces_id
            FROM registrations r JOIN users u ON u.id = r.student_id JOIN stops s ON s.id = r.stop_id
            WHERE r.route_id = ? AND r.semester_id = ? AND r.status = 'pending'
            ORDER BY s.position, u.login_id
            """, (route_id, semester_id))
        return paid, unpaid

    def defaulters(self, semester):
        today = self.clock.today()
        if today <= semester.due_date:
            return []
        rows = self._all(
            """
            SELECT u.id AS student_id, u.login_id AS roll_no, u.full_name, u.phone, u.email,
                   ro.code AS route_code, ro.name AS route_name, ro.fee, s.name AS stop_name
            FROM registrations r JOIN users u ON u.id = r.student_id
            JOIN routes ro ON ro.id = r.route_id JOIN stops s ON s.id = r.stop_id
            WHERE r.semester_id = ? AND r.status = 'pending' AND r.replaces_id IS NULL
            ORDER BY ro.code, u.login_id
            """, (semester.id,))
        result = []
        for row in rows:
            item = dict(row)
            item["days_late"] = semester.days_late(today)
            item["late_fee"] = self.fees.late_fee(semester, today)
            item["total_due"] = item["fee"] + item["late_fee"]
            result.append(item)
        return result

    def summary(self, semester_id):
        s = {"s": semester_id}
        today = self.clock.today().isoformat()
        return {
            "collected": self._value("SELECT COALESCE(SUM(amount), 0) FROM payments WHERE semester_id = :s"
                                     " AND status IN ('paid', 'refunded')", s),
            "refunded": self._value("SELECT COALESCE(SUM(f.amount), 0) FROM refunds f JOIN payments p"
                                    " ON p.id = f.payment_id WHERE p.semester_id = :s AND f.status = 'completed'", s),
            "students_paid": self._value("SELECT COUNT(*) FROM registrations WHERE semester_id = :s"
                                         " AND status = 'active'", s),
            "students_unpaid": self._value("SELECT COUNT(*) FROM registrations WHERE semester_id = :s"
                                           " AND status = 'pending' AND replaces_id IS NULL", s),
            "processing": self._value("SELECT COUNT(*) FROM payments WHERE status = 'processing'"),
            "unverified": self._value("SELECT COUNT(*) FROM payments WHERE semester_id = :s"
                                      " AND status = 'paid' AND verified_at IS NULL", s),
            "pending_refunds": self._value("SELECT COUNT(*) FROM refunds WHERE status = 'pending'"),
            "open_incidents": self._value("SELECT COUNT(*) FROM incidents WHERE status = 'open'"),
            "paid_today": self._value("SELECT COUNT(*) FROM payments WHERE status = 'paid'"
                                      " AND substr(paid_at, 1, 10) = ?", (today,)),
        }
