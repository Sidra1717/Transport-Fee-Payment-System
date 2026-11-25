---
title: D3 Design Document
subtitle: Campus Transport Fee Payment System
phase: Phase 3 - Design
---

## 1. Architecture

The system is a **layered (3-tier) web application**. Each layer only calls the layer below it.

```mermaid
flowchart TB
  subgraph Client["Client (browser on phone or PC)"]
    B1[Student screens]
    B2[Transport office screens]
    B3[Bus staff screens]
  end

  subgraph Server["Python server (Flask + waitress)"]
    direction TB
    W["Web layer - Flask blueprints<br/>auth, student, office, staff<br/>login_required, CSRF check, templates"]
    S["Service layer - business rules<br/>PaymentService, EnrollmentService, RouteChangeService,<br/>PassService, RefundService, ReportService, AuthService, FeeCalculator"]
    R["Repository layer - all SQL<br/>UserRepository, PaymentRepository, PassRepository, ..."]
    W --> S --> R
  end

  DB[("SQLite database<br/>transport.db (WAL mode)")]
  GW["Mock payment gateway<br/>(MockPaymentGateway + its own ledger tables)"]

  Client -- "HTTPS / HTML forms" --> W
  R --> DB
  S -- "charge / lookup / refund<br/>(idempotent by reference)" --> GW
  GW --> DB
```

| Layer | Responsibility | Files |
|---|---|---|
| Presentation | HTML pages (Jinja templates), CSS, a small amount of JavaScript (tabs, countdown, auto refresh) | `transport/templates`, `transport/static` |
| Web / controller | URL routing, reading forms, login and role checks, CSRF, flash messages | `transport/web/*.py` |
| Service | All business rules: pricing, late fee, quotes, payment states, route change, pass checks, refunds, reports | `transport/services/*.py` |
| Repository | Every SQL statement, mapping rows to model objects | `transport/repositories.py` |
| Model | Domain classes with their own small rules (e.g. `Semester.days_late`) | `transport/models.py` |
| Data | SQLite tables and indexes | `transport/schema.sql` |
| External | Mock gateway, behind the `PaymentGateway` interface so a real gateway could replace it | `services/payment_gateway.py` |

**Why layered:** the services contain the important logic (constraints A and B) and do not depend on Flask,
so they can be tested directly with a fake clock. Swapping the mock gateway for a real one only needs a new
class implementing `PaymentGateway`.

## 2. Technology choice

| Need | Choice | Reason | Alternatives considered |
|---|---|---|---|
| Language | **Python 3.12** | Required focus of the course (OOP); whole team knows it; clear syntax for viva | Java (more boilerplate), PHP |
| Web framework | **Flask 3** | Small, easy to learn, nothing hidden: we write the classes ourselves, which suits an OOP course | Django (too much built in, ORM hides the design), FastAPI (API-first, we need HTML pages) |
| Database | **SQLite** (standard `sqlite3` module) | Comes with Python, no server to install, supports transactions, partial unique indexes and WAL mode for concurrent reads; enough for one campus | MySQL/PostgreSQL (better for many campuses, but extra setup for every member and the examiner) |
| Templates / UI | **Jinja2 + hand-written CSS + plain JavaScript** | No build step, loads fast on phones, full control over the look | Bootstrap/React (heavier, generic look, build tools) |
| Production server | **waitress** | Pure Python, multi-threaded, works on Windows | gunicorn (Linux only) |
| QR codes | **qrcode** library (SVG output) | No image library needed | JS QR library |
| Passwords | **Werkzeug** `generate_password_hash` (scrypt) | Comes with Flask, salted and slow by design | bcrypt (extra dependency) |
| Testing | **pytest** + `requests` for the load test | Standard, simple asserts | unittest |
| Version control | **Git + GitHub** | Required; history shows every member's commits | |

## 3. Class diagram

```mermaid
classDiagram
  direction TB
  class User {
    +id
    +login_id
    +full_name
    +password_hash
    +role
    +home_endpoint
    +from_row(row)$ User
    +has_role(roles) bool
  }
  class Student { +roll_no }
  class OfficeStaff
  class BusStaff
  User <|-- Student
  User <|-- OfficeStaff
  User <|-- BusStaff

  class Semester {
    +start_date
    +end_date
    +due_date
    +late_fee_type
    +late_fee_amount
    +late_fee_cap
    +days_late(day) int
    +remaining_days(day) int
    +total_days int
  }
  class Payment {
    +reference
    +amount
    +status
    +quote_expires_at
    +quote_expired(now) bool
  }
  class BusPass { +code +status +valid_until +is_usable(today) bool }

  class PaymentGateway {
    <<abstract>>
    +charge(ref, amount, instrument)*
    +lookup(ref)*
    +refund(txn, amount, ref)*
  }
  class MockPaymentGateway
  PaymentGateway <|-- MockPaymentGateway

  class PaymentInstrument {
    <<abstract>>
    +validate(today)*
    +masked()*
    +sandbox_outcome()
  }
  class CardPayment
  class WalletPayment
  class RaastPayment
  PaymentInstrument <|-- CardPayment
  PaymentInstrument <|-- WalletPayment
  PaymentInstrument <|-- RaastPayment

  class Clock { <<abstract>> +now() +today() }
  class SystemClock
  class FixedClock
  Clock <|-- SystemClock
  Clock <|-- FixedClock

  class FeeCalculator {
    +late_fee(semester, day) int
    +semester_fee(fee, semester, day) FeeBreakdown
    +route_change(old, new, semester, day) RouteChangeQuote
  }
  class PaymentService {
    +quote_for(registration) Payment
    +submit(ref, student_id, instrument) Payment
    +reconcile(payment) Payment
    +verify(payment_id, staff) bool
  }
  class EnrollmentService { +choose_route() +activate(reg_id) +cancel() }
  class RouteChangeService { +options() +request() +cancel_pending() }
  class PassService { +issue(reg) +revoke_for_registration() +check(code, bus, staff) }
  class RefundService { +create_pending() +process() +cancel_and_refund() }
  class AuthService { +login() +register_student() }
  class LoginThrottle { +is_locked(key) +record_failure(key) +reset(key) }

  PaymentService --> PaymentGateway
  PaymentService --> FeeCalculator
  PaymentService --> EnrollmentService
  EnrollmentService --> PassService
  RouteChangeService --> PaymentService
  RouteChangeService --> RefundService
  RefundService --> PaymentGateway
  AuthService --> LoginThrottle
  PaymentService ..> PaymentInstrument
  PaymentService ..> Clock
```

OOP principles used:

- **Inheritance:** `Student`, `OfficeStaff` and `BusStaff` are `User`s. Card, wallet and Raast payments are
  `PaymentInstrument`s. `SystemClock` and `FixedClock` are `Clock`s.
- **Abstraction:** `PaymentGateway` and `PaymentInstrument` are abstract base classes. Services depend on
  the interface, not on the mock.
- **Polymorphism:** `PaymentService.submit()` calls `instrument.validate()` and `instrument.masked()`
  without knowing the concrete type. `User.from_row()` returns the right subclass, and each subclass has
  its own `home_endpoint`.
- **Encapsulation:** SQL is hidden inside repositories. Payment state changes happen only through methods
  that check the previous state.
- **Dependency injection:** every service receives its repositories, clock and gateway through the
  constructor (built by the `Services` class), so tests can pass a `FixedClock` or a slower gateway.

## 4. Database design

### 4.1 ERD

```mermaid
erDiagram
  USERS ||--o{ REGISTRATIONS : "registers"
  USERS ||--o{ PAYMENTS : "makes"
  USERS ||--o{ PASSES : "holds"
  USERS ||--o{ PASS_CHECKS : "performs (bus staff)"
  USERS ||--o{ INCIDENTS : "reports (bus staff)"
  SEMESTERS ||--o{ REGISTRATIONS : "for"
  SEMESTERS ||--o{ PAYMENTS : "in"
  ROUTES ||--o{ STOPS : "has"
  ROUTES ||--o{ BUSES : "runs"
  ROUTES ||--o{ REGISTRATIONS : "chosen in"
  STOPS ||--o{ REGISTRATIONS : "pickup at"
  REGISTRATIONS ||--o{ PAYMENTS : "paid by"
  REGISTRATIONS ||--o| PASSES : "gives"
  REGISTRATIONS |o--o| REGISTRATIONS : "replaces (route change)"
  PAYMENTS ||--o{ REFUNDS : "refunded by"
  BUSES ||--o{ PASS_CHECKS : "on"
  BUSES ||--o{ INCIDENTS : "on"
  PASSES ||--o{ PASS_CHECKS : "checked"

  USERS { int id PK
    text login_id UK "roll no or staff id"
    text full_name
    text email
    text phone
    text password_hash
    text role "student|office|bus_staff"
    int is_active }
  SEMESTERS { int id PK
    text name UK
    date start_date
    date end_date
    date due_date
    text late_fee_type "none|flat|per_day"
    int late_fee_amount
    int late_fee_cap
    int is_current }
  ROUTES { int id PK
    text code UK
    text name
    int fee
    int is_active }
  STOPS { int id PK
    int route_id FK
    text name
    text pickup_time
    int position }
  BUSES { int id PK
    text bus_no UK
    int route_id FK
    int capacity }
  REGISTRATIONS { int id PK
    int student_id FK
    int semester_id FK
    int route_id FK
    int stop_id FK
    text status "pending|active|superseded|cancelled"
    int replaces_id FK }
  PAYMENTS { int id PK
    text reference UK "idempotency key"
    int student_id FK
    int registration_id FK
    int semester_id FK
    text purpose "semester_fee|route_change"
    int route_fee
    int late_fee
    int amount
    text status "quoted|processing|paid|failed|expired|refunded"
    text gateway_txn_id
    datetime quote_expires_at
    int verified_by FK }
  REFUNDS { int id PK
    text reference UK
    int payment_id FK
    int amount
    text status "pending|completed" }
  PASSES { int id PK
    text code UK "signed"
    int registration_id FK "unique"
    int route_id FK
    text status "active|revoked"
    date valid_until
    text revoke_reason }
  PASS_CHECKS { int id PK
    int staff_id FK
    int bus_id FK
    text code
    text result
    int pass_id FK }
  INCIDENTS { int id PK
    int reported_by FK
    int bus_id FK
    text roll_no
    text reason
    text status "open|closed" }
  LOGIN_ATTEMPTS { text login_key PK
    int failed_count
    datetime locked_until }
```

The mock gateway keeps two separate tables, `mock_gateway_ledger` and `mock_gateway_refunds`. They stand
in for the bank's own records and are only accessed through `MockPaymentGateway`, never by our services.

### 4.2 How the ERD supports each feature

| Feature | Tables |
|---|---|
| Sign up / log in, lockout | `users`, `login_attempts` |
| Routes, stops, buses, fees | `routes`, `stops`, `buses` |
| Due date & late-fee rule | `semesters` |
| Choose route & stop | `registrations` (status `pending`) |
| Pay, quote locking, constraint A | `payments` (+ gateway ledger) |
| Receipt | `payments` joined with `users`, `registrations`, `routes`, `stops` |
| Digital pass | `passes` |
| Route change (constraint B) | new `registrations` row with `replaces_id`, old one `superseded`, old pass `revoked` |
| Verify | `payments.verified_by / verified_at / verify_note` |
| Refunds | `refunds` |
| Paid/unpaid lists, reports | `registrations` + `payments` + `refunds` |
| Pass checks, reports from bus staff | `pass_checks`, `incidents` |

### 4.3 Integrity rules enforced by the database

| Rule | How |
|---|---|
| One active registration per student per semester | `UNIQUE INDEX ... ON registrations(student_id, semester_id) WHERE status = 'active'` |
| One pending registration (or pending change) per student per semester | same, `WHERE status = 'pending'` |
| **Never two live payments for one registration (constraint A)** | `UNIQUE INDEX ux_one_live_payment ON payments(registration_id) WHERE status IN ('processing','paid')` |
| A payment reference is never reused | `payments.reference UNIQUE` (and `mock_gateway_ledger.merchant_ref UNIQUE`) |
| One pass per registration | `passes.registration_id UNIQUE` |
| Valid values only | `CHECK` constraints on all status / role / type columns; `amount > 0`, `fee >= 0` |
| No orphan rows | Foreign keys with `PRAGMA foreign_keys = ON` |

## 5. Payment flow and constraint A

### 5.1 Payment states

```mermaid
stateDiagram-v2
  [*] --> quoted: student opens pay page
  quoted --> expired: 15 min passed / route choice changed
  quoted --> processing: Pay pressed (only one request wins)
  processing --> paid: gateway says captured
  processing --> failed: gateway declined / reversed / no record after 2 min
  processing --> processing: timeout, gateway still pending
  paid --> refunded: office cancels & refunds
  failed --> [*]
  expired --> [*]
```

Every transition is a single SQL `UPDATE ... WHERE id = ? AND status = '<previous>'`. If the row is no
longer in the previous state (because another request got there first), the update changes 0 rows and the
second request does nothing.

### 5.2 Sequence diagram - payment including timeout (constraint A)

```mermaid
sequenceDiagram
  autonumber
  actor S as Student
  participant W as Web (student_routes)
  participant P as PaymentService
  participant DB as Database
  participant G as Mock gateway

  S->>W: GET /student/pay
  W->>P: quote_for(registration)
  P->>DB: BEGIN IMMEDIATE, then live payment? open quote?
  alt no quote yet or old one expired
    P->>DB: INSERT payment (status quoted, ref TF-..., amount, expires +15 min)
  end
  P-->>W: quote
  W-->>S: Payment page (amount held 15:00)

  S->>W: POST /student/pay/{ref} (card details)
  W->>P: submit(ref, student, CardPayment)
  P->>P: instrument.validate()
  P->>DB: UPDATE status='processing' WHERE id=? AND status='quoted'
  alt 0 rows updated (double click / second tab)
    P-->>W: current payment (no new charge)
  else 1 row updated
    P->>G: charge(ref, amount, card)
    alt approved
      G-->>P: captured, txn id
      P->>DB: BEGIN, then UPDATE status='paid' WHERE status='processing'
      P->>DB: activate registration, INSERT pass, then COMMIT
      W-->>S: Payment received - receipt & pass
    else declined
      G-->>P: declined
      P->>DB: UPDATE status='failed'
      W-->>S: Not completed, nothing charged, try again
    else timeout (money may have been taken)
      G--xP: no reply
      Note over P,DB: payment stays 'processing'.<br/>NOT marked paid, NOT marked failed.
      W-->>S: Confirming with your bank... don't pay again
    end
  end

  loop status page refreshes every 4 s / office "Check status" / flask reconcile
    S->>W: GET /student/payments/{ref}
    W->>P: reconcile(payment)
    P->>G: lookup(ref)
    alt captured
      G-->>P: captured
      P->>DB: mark paid + issue pass (same as above)
    else reversed / declined
      G-->>P: reversed
      P->>DB: mark failed ("bank reversed, no money taken")
    else no record and > 2 min since submit
      G-->>P: none
      P->>DB: mark failed ("never reached the bank")
    else still pending
      G-->>P: pending
    end
  end

  opt student presses Pay again on the same reference
    S->>W: POST /student/pay/{ref}
    W->>P: submit(...)
    P-->>W: status is processing/paid, nothing to do
  end
```

### 5.3 The five safeguards

1. **Quote with a unique reference.** The amount and reference are fixed before Pay is pressed.
2. **Conditional update** `quoted -> processing`. Only one request can start the charge.
3. **Partial unique index** on live payments per registration. Even a bug in the code could not create two.
4. **Idempotency key.** The gateway receives our reference; a repeated reference returns the first result
   instead of charging again.
5. **Never guess after a timeout.** Only a gateway answer of `captured` moves a payment to `paid`. Unknown
   results are resolved by `reconcile()`.

Refunds use the same pattern: the refund row (with its own reference) is written first, then the gateway
is called with that reference, so processing the same refund twice cannot pay out twice.

### 5.4 Fee changed during payment (scenario 8)

**Rule:** the amount is locked when the quote is created and held for 15 minutes. A fee change by the office
affects only quotes created after it. When a quote expires, the next one uses the current fee. The late fee
follows the same rule. It is calculated when the quote is created, so a quote made at 11:55 pm on the due
date is still honoured at 12:05 am.

## 6. Route change design (constraint B)

```
difference = (new route fee - current route fee) x (days left / total days in semester)
             rounded to the nearest Rs 10, "days left" includes the day of the change
```

Example: semester 125 days, change on day 63 (63 days left), R-01 Rs 20,000 to R-02 Rs 30,000:
10,000 x 63/125 = Rs 5,040 to pay.

```mermaid
sequenceDiagram
  autonumber
  actor S as Student
  participant RC as RouteChangeService
  participant PS as PaymentService
  participant ES as EnrollmentService
  participant PA as PassService
  participant DB as Database

  S->>RC: request(new route, stop)
  RC->>DB: BEGIN, then active registration? pending change?
  RC->>RC: FeeCalculator.route_change(old fee, new fee, semester, today)
  alt same route, other stop
    RC->>DB: update stop on registration and pass
  else difference > 0
    RC->>DB: INSERT registration (pending, replaces_id = old)
    RC->>PS: quote_for(new registration)
    Note over S,DB: old pass still valid until paid
    S->>PS: pay difference (normal payment flow, constraint A applies)
    PS->>ES: activate(new registration)
    ES->>DB: old registration -> superseded
    ES->>PA: revoke old pass ("Route changed to R-02 on ...")
    ES->>DB: new registration -> active
    ES->>PA: issue new pass
  else difference <= 0
    RC->>ES: activate(new registration) (same steps, at once)
    RC->>DB: INSERT refund (pending) for |difference|
  end
  RC->>DB: COMMIT
```

Superseding the old registration, revoking the old pass and issuing the new pass happen **inside one
transaction**, so a student can never end up with two working passes, or none.

## 7. Bus pass design

- Code format `TP-XXXXXXXX-SSSS`. The 8 middle characters are random. `SSSS` is the first 4 characters of
  `HMAC-SHA256(secret key, middle part)`. The alphabet leaves out 0/O/1/I so codes are easy to read out.
- The QR code contains the URL `/staff/check?code=...`, so bus staff can scan it with any phone camera.
- Check order: signature -> exists -> not revoked -> not past `valid_until` (semester end) -> pass route =
  bus route. The first failure decides the reason shown. Every check is logged in `pass_checks`.
- A live clock on the student's pass screen makes screenshots easy to spot.

## 8. Security design

| Threat | Control |
|---|---|
| Password theft from database | Salted scrypt hashes (Werkzeug) |
| Guessing passwords / finding valid roll numbers | Same error for unknown ID and wrong password; dummy hash check so timing is similar; lock ID after 5 failures, IP after 20, for 15 min |
| Cross-site request forgery | Random CSRF token in the session, required on every POST |
| Students seeing others' data | Every student query filters by the logged-in student's id; role decorator on every page |
| Fake passes | HMAC-signed codes; database lookup |
| Card data exposure | Card number and CVV never stored; only `Card **** 4242` |
| Session theft | HttpOnly, SameSite=Lax cookies; session cleared on login |
| Open redirect after login | `next` parameter must be a local path |

## 9. Wireframes

Low-fidelity wireframes drawn before building the screens. The final screens follow them (see screenshots
in D5/D6).

<div class="wf-grid">

<div class="wf"><div class="wf-title">W1 - Log in</div>
<div class="wf-bar">LOGO Point Transport</div>
<div class="wf-row"><div class="wf-box dark" style="flex:1;height:120px">Why use it<br>- pick route<br>- pay online<br>- pass on phone</div>
<div style="flex:1"><div class="wf-label">Roll number / staff ID</div><div class="wf-input"></div><div class="wf-label">Password</div><div class="wf-input"></div><div class="wf-btn">Log in</div><div class="wf-small">New student? Create account</div></div></div>
</div>

<div class="wf"><div class="wf-title">W2 - Choose route</div>
<div class="wf-bar">LOGO  Home | My pass | Route | History</div>
<div class="wf-h">Choose your route</div>
<div class="wf-box sel">( o ) [R-01] Gulshan ........ Rs 27,000<br>&nbsp;&nbsp;&nbsp;&nbsp;( o ) Nipa Chowrangi 06:45<br>&nbsp;&nbsp;&nbsp;&nbsp;(&nbsp;&nbsp;) Civic Centre 06:52</div>
<div class="wf-box">(&nbsp;&nbsp;) [R-02] North Nazimabad .. Rs 29,000</div>
<div class="wf-box">(&nbsp;&nbsp;) [R-03] Defence / Clifton  Rs 34,000</div>
<div class="wf-btn" style="width:40%">Continue to payment</div>
</div>

<div class="wf"><div class="wf-title">W3 - Payment</div>
<div class="wf-bar">LOGO  Home | My pass | Route | History</div>
<div class="wf-row"><div style="flex:1.5"><div class="wf-tabs">[Card] Wallet  Raast</div><div class="wf-label">Name on card</div><div class="wf-input"></div><div class="wf-label">Card number</div><div class="wf-input"></div><div class="wf-row"><div class="wf-input" style="flex:1"></div><div class="wf-input" style="flex:1"></div></div><div class="wf-btn">Pay Rs 27,000</div></div>
<div style="flex:1"><div class="wf-box">Summary<br>Route / stop<br>Fee ...... 27,000<br>Late fee ...... 0<br><b>Total ... 27,000</b><br><small>held for 14:59</small></div><div class="wf-box note">Don't pay twice if bank is slow</div></div></div>
</div>

<div class="wf"><div class="wf-title">W4 - Bus pass (phone)</div>
<div class="wf-phone">
<div class="wf-box yellow">POINT BUS PASS &nbsp;&nbsp; [R-01]</div>
<div class="wf-row"><div style="flex:1">Name<br>Roll no<br>Route / Stop<br>Valid till</div><div class="wf-qr">QR</div></div>
<div class="wf-small">- - - - - - - - - - - - -</div>
<div class="wf-row"><b>TP-XXXX-XXXX</b><span style="margin-left:auto">(o) 08:15:02</span></div>
</div></div>

<div class="wf"><div class="wf-title">W5 - Bus staff check (phone)</div>
<div class="wf-phone">
<div class="wf-box dark">On bus KB-1101 &middot; R-01 &nbsp; [change v]</div>
<div class="wf-label">Pass code</div><div class="wf-input"></div><div class="wf-btn">Check pass</div>
<div class="wf-box red"><b>REJECTED - Wrong route</b><br>Pass is for R-02, bus runs R-01<br>Name, roll no</div>
<div class="wf-btn ghost">Report this student</div>
</div></div>

<div class="wf"><div class="wf-title">W6 - Office overview</div>
<div class="wf-bar">LOGO Overview | Payments | Route lists | Reports | Routes | Semester | Refunds | ...</div>
<div class="wf-row"><div class="wf-box" style="flex:1">Collected<br><b>Rs X</b></div><div class="wf-box" style="flex:1">Paid<br><b>N</b></div><div class="wf-box" style="flex:1">Not paid<br><b>N</b></div><div class="wf-box" style="flex:1">Not verified<br><b>N</b></div></div>
<div class="wf-row"><div class="wf-box" style="flex:2;height:70px">By route table: code | fee | paid | unpaid | [bar] | net</div><div class="wf-box" style="flex:1;height:70px">Latest bus reports</div></div>
</div>

<div class="wf"><div class="wf-title">W7 - Route-wise list</div>
<div class="wf-bar">LOGO Overview | Payments | Route lists | ...</div>
<div class="wf-row"><b>R-01 Gulshan</b><span style="margin-left:auto">[CSV] [Print]</span></div>
<div class="wf-row"><div class="wf-box" style="flex:1;height:70px">PAID (n)<br>roll | name | stop | date</div><div class="wf-box" style="flex:1;height:70px">NOT PAID (n)<br>roll | name | stop | mobile</div></div>
</div>

<div class="wf"><div class="wf-title">W8 - Payment confirming (timeout)</div>
<div class="wf-bar">LOGO  Home | My pass | Route | History</div>
<div class="wf-box" style="text-align:center">( spinner )<br><b>Confirming with your bank...</b><br>Ref TF-... Rs 27,000<br><span class="note">Bank didn't reply. Page updates by itself. Don't pay again.</span></div>
</div>

</div>

### Screen flow

```mermaid
flowchart LR
  L[Log in] -->|student| H[Home]
  L --> R0[Sign up] --> CR[Choose route]
  H --> CR --> PAY[Payment] --> ST{Status}
  ST -->|paid| RC[Receipt] & PS[Bus pass]
  ST -->|confirming| ST
  ST -->|failed| PAY
  H --> CH[Change route] --> PAY
  H --> HI[History]
  L -->|office| OD[Overview] --> OP[Payments] & RL[Route lists] & RP[Reports] & RT[Routes & fees] & SE[Semester] & RF[Refunds] & SD[Students] & IN[Bus reports]
  L -->|bus staff| SC[Check pass] --> SR[Report student]
```
