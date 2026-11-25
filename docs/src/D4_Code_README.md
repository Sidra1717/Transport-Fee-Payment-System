---
title: D4 Code & README
subtitle: Campus Transport Fee Payment System
phase: Phase 4 - Development
---

## 1. Repository

**GitHub:** {{GITHUB}}

The full source code, tests and documents are in this repository. The `README.md` at its root has the
setup and run steps, demo accounts, sandbox payment numbers and an explanation of the design. Each member
commits their own work so the commit history shows who built what (see the contribution sheet).

## 2. Setup and run (from README)

```bash
git clone {{GITHUB}}.git
cd Transport-Fee-Payment-System
python -m venv .venv
.venv\Scripts\activate          # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python run.py                   # open http://127.0.0.1:5000
```

Demo data loads automatically on the first run.

| Role | Login | Password |
|---|---|---|
| Student (paid) | 23K-0412 | Student@123 |
| Student (not paid) | 23K-0523 | Student@123 |
| Student (no route yet) | 23K-1189 | Student@123 |
| Transport office | TO-01 | Staff@123 |
| Bus staff | BS-01 | Staff@123 |

Tests: `python -m pytest` (44 tests). Load test: `python load_test.py` while the server is running.

## 3. Code structure

| Path | What it contains |
|---|---|
| `run.py` | Starts the server (waitress, or Flask dev server with `--debug`); seeds demo data on first run |
| `transport/__init__.py` | `create_app()` - builds the Flask app with config, database, clock and gateway |
| `transport/config.py` | All settings in one class (quote minutes, lockout limits, gateway delay) |
| `transport/schema.sql` | Tables, CHECK constraints, unique and partial unique indexes |
| `transport/database.py` | `Database` class and `transaction()` helper (`BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK`) |
| `transport/models.py` | Domain classes (`User` and subclasses, `Semester`, `Route`, `Payment`, `BusPass`, ...) |
| `transport/repositories.py` | One repository class per table; the only place with SQL |
| `transport/services/` | Business logic, one class per area (payments, route change, passes, refunds, reports, auth, fees, gateway) |
| `transport/web/` | Flask blueprints for auth, student, office and bus staff + helpers (login_required, CSRF, filters) |
| `transport/templates/`, `static/` | HTML templates, CSS and JavaScript |
| `transport/seed.py`, `cli.py` | Demo data; `flask seed`, `flask reconcile`, `flask backup` commands |
| `tests/` | 44 pytest test cases |
| `load_test.py` | HTTP load test for scenario 9 |
| `docs/` | These documents (Markdown sources + PDFs), screenshots and test evidence |

## 4. Feature checklist (assignment section 2)

| Feature | Where in code | Status |
|---|---|---|
| Sign up / log in with roll number | `web/auth_routes.py`, `services/auth_service.py` | Done |
| Choose route and pickup stop | `student_routes.choose_route`, `EnrollmentService.choose_route` | Done |
| See fee, due date and late fee | `student_routes.dashboard`, `FeeCalculator` | Done |
| Pay online (simulated) | `PaymentService`, `MockPaymentGateway`, card / wallet / Raast | Done |
| E-receipt and digital bus pass | `templates/student/receipt.html`, `pass.html`, `PassService.issue` | Done |
| Payment history | `student_routes.history` | Done |
| Add/edit routes, stops, fees | `office_routes` (routes, stops, buses) | Done |
| Set due date and late-fee rule | `office_routes.semester` | Done |
| Verify and refund payments | `PaymentService.verify`, `RefundService` | Done |
| Route-wise paid/unpaid list | `office_routes.roster`, `ReportService.roster` | Done |
| Semester reports (collection, defaulters) | `office_routes.reports`, `ReportService` | Done |
| Bus staff: check pass for bus and route | `staff_routes.check`, `PassService.check` | Done |
| Bus staff: report student without pass | `staff_routes.report` | Done |
| Mock payment service, no real money | `services/payment_gateway.py` | Done |
| Constraint A | `PaymentService.submit / reconcile`, `ux_one_live_payment` index | Done |
| Constraint B | `RouteChangeService`, `EnrollmentService.activate` | Done |

## 5. Coding conventions

- PEP 8 naming; classes in `CamelCase`, functions in `snake_case`.
- Money stored as whole rupees (`INTEGER`), never floats.
- Dates and times stored as ISO strings; all "now" values come from the `Clock` object.
- No SQL outside `repositories.py` (reports are the one read-only exception, in `ReportService`).
- Every state change on a payment, refund or pass uses `WHERE status = <expected>` so it cannot happen twice.
