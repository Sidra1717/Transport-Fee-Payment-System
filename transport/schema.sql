-- Campus Transport Fee Payment System - database schema (SQLite)
-- Money is stored as whole rupees (INTEGER). Dates are ISO strings.

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    login_id      TEXT    NOT NULL UNIQUE COLLATE NOCASE,   -- roll no for students, staff id for staff
    full_name     TEXT    NOT NULL,
    email         TEXT,
    phone         TEXT,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL CHECK (role IN ('student', 'office', 'bus_staff')),
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS login_attempts (
    login_key      TEXT PRIMARY KEY,          -- "id:<login id>" or "ip:<address>"
    failed_count   INTEGER NOT NULL DEFAULT 0,
    last_failed_at TEXT,
    locked_until   TEXT
);

CREATE TABLE IF NOT EXISTS semesters (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE,
    start_date      TEXT    NOT NULL,
    end_date        TEXT    NOT NULL,
    due_date        TEXT    NOT NULL,
    late_fee_type   TEXT    NOT NULL DEFAULT 'flat' CHECK (late_fee_type IN ('none', 'flat', 'per_day')),
    late_fee_amount INTEGER NOT NULL DEFAULT 0,
    late_fee_cap    INTEGER NOT NULL DEFAULT 0,     -- only used for per_day (0 = no cap)
    is_current      INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS routes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    code       TEXT    NOT NULL UNIQUE,
    name       TEXT    NOT NULL,
    fee        INTEGER NOT NULL CHECK (fee >= 0),
    is_active  INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS stops (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id    INTEGER NOT NULL REFERENCES routes(id),
    name        TEXT    NOT NULL,
    pickup_time TEXT,
    position    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS buses (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    bus_no   TEXT    NOT NULL UNIQUE,
    route_id INTEGER NOT NULL REFERENCES routes(id),
    capacity INTEGER NOT NULL DEFAULT 50
);

-- A student's choice of route for one semester.
-- pending    -> chosen but not paid yet (or a route change waiting for payment)
-- active     -> paid, has a pass
-- superseded -> replaced by a route change
-- cancelled  -> refunded / withdrawn
CREATE TABLE IF NOT EXISTS registrations (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id   INTEGER NOT NULL REFERENCES users(id),
    semester_id  INTEGER NOT NULL REFERENCES semesters(id),
    route_id     INTEGER NOT NULL REFERENCES routes(id),
    stop_id      INTEGER NOT NULL REFERENCES stops(id),
    status       TEXT    NOT NULL CHECK (status IN ('pending', 'active', 'superseded', 'cancelled')),
    replaces_id  INTEGER REFERENCES registrations(id),
    created_at   TEXT    NOT NULL,
    activated_at TEXT,
    ended_at     TEXT
);

-- At most one active and one pending registration per student per semester.
CREATE UNIQUE INDEX IF NOT EXISTS ux_one_active_registration
    ON registrations(student_id, semester_id) WHERE status = 'active';
CREATE UNIQUE INDEX IF NOT EXISTS ux_one_pending_registration
    ON registrations(student_id, semester_id) WHERE status = 'pending';

-- quoted -> processing -> paid | failed ; quoted -> expired ; paid -> refunded
CREATE TABLE IF NOT EXISTS payments (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    reference        TEXT    NOT NULL UNIQUE,      -- also sent to the gateway as the idempotency key
    student_id       INTEGER NOT NULL REFERENCES users(id),
    registration_id  INTEGER NOT NULL REFERENCES registrations(id),
    semester_id      INTEGER NOT NULL REFERENCES semesters(id),
    purpose          TEXT    NOT NULL CHECK (purpose IN ('semester_fee', 'route_change')),
    route_fee        INTEGER NOT NULL,             -- base amount locked in the quote
    late_fee         INTEGER NOT NULL DEFAULT 0,
    amount           INTEGER NOT NULL CHECK (amount > 0),
    method           TEXT,
    paid_from        TEXT,                         -- masked card / wallet number
    status           TEXT    NOT NULL CHECK (status IN ('quoted', 'processing', 'paid', 'failed', 'expired', 'refunded')),
    gateway_txn_id   TEXT,
    failure_reason   TEXT,
    quote_expires_at TEXT    NOT NULL,
    created_at       TEXT    NOT NULL,
    submitted_at     TEXT,
    paid_at          TEXT,
    verified_by      INTEGER REFERENCES users(id),
    verified_at      TEXT,
    verify_note      TEXT
);

-- Database-level guard for constraint A: a registration can never have two
-- payments that are in flight or completed at the same time.
CREATE UNIQUE INDEX IF NOT EXISTS ux_one_live_payment
    ON payments(registration_id) WHERE status IN ('processing', 'paid');

CREATE INDEX IF NOT EXISTS ix_payments_student ON payments(student_id);
CREATE INDEX IF NOT EXISTS ix_payments_status  ON payments(status);

CREATE TABLE IF NOT EXISTS refunds (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    reference        TEXT    NOT NULL UNIQUE,
    payment_id       INTEGER NOT NULL REFERENCES payments(id),
    amount           INTEGER NOT NULL CHECK (amount > 0),
    reason           TEXT    NOT NULL,
    status           TEXT    NOT NULL CHECK (status IN ('pending', 'completed')),
    gateway_refund_id TEXT,
    created_by       INTEGER REFERENCES users(id),
    processed_by     INTEGER REFERENCES users(id),
    created_at       TEXT    NOT NULL,
    completed_at     TEXT
);

CREATE TABLE IF NOT EXISTS passes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT    NOT NULL UNIQUE,
    student_id      INTEGER NOT NULL REFERENCES users(id),
    registration_id INTEGER NOT NULL UNIQUE REFERENCES registrations(id),
    semester_id     INTEGER NOT NULL REFERENCES semesters(id),
    route_id        INTEGER NOT NULL REFERENCES routes(id),
    stop_id         INTEGER NOT NULL REFERENCES stops(id),
    status          TEXT    NOT NULL CHECK (status IN ('active', 'revoked')),
    issued_at       TEXT    NOT NULL,
    valid_until     TEXT    NOT NULL,
    revoked_at      TEXT,
    revoke_reason   TEXT
);

CREATE TABLE IF NOT EXISTS pass_checks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_id   INTEGER NOT NULL REFERENCES users(id),
    bus_id     INTEGER REFERENCES buses(id),
    code       TEXT    NOT NULL,
    result     TEXT    NOT NULL,       -- valid / fake / revoked / expired / wrong_route / ...
    pass_id    INTEGER REFERENCES passes(id),
    checked_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS incidents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    reported_by INTEGER NOT NULL REFERENCES users(id),
    bus_id      INTEGER REFERENCES buses(id),
    roll_no     TEXT,
    pass_code   TEXT,
    reason      TEXT    NOT NULL,
    notes       TEXT,
    status      TEXT    NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    created_at  TEXT    NOT NULL
);

-- ---------------------------------------------------------------------------
-- Tables below belong to the MOCK payment gateway, not to our system.
-- They stand in for the bank's own records so we can simulate timeouts,
-- late confirmations and reversals. Our code only reaches them through
-- the MockPaymentGateway class.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mock_gateway_ledger (
    txn_id        TEXT    PRIMARY KEY,
    merchant_ref  TEXT    NOT NULL UNIQUE,
    amount        INTEGER NOT NULL,
    method        TEXT    NOT NULL,
    account       TEXT,
    status        TEXT    NOT NULL,   -- captured / declined / pending / reversed
    final_status  TEXT,               -- what a pending txn turns into
    message       TEXT,
    visible_after TEXT,
    created_at    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS mock_gateway_refunds (
    refund_id  TEXT    PRIMARY KEY,
    refund_ref TEXT    NOT NULL UNIQUE,
    txn_id     TEXT    NOT NULL,
    amount     INTEGER NOT NULL,
    created_at TEXT    NOT NULL
);
