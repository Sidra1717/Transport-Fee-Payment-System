# Campus Transport Fee Payment System

FAST-NUCES Karachi point bus fee, paid online. Students pick a route and stop, pay through a mock payment
gateway (card, JazzCash/Easypaisa or Raast QR) and get an e-receipt and a digital bus pass. The transport
office manages routes, stops, fees, the due date and late-fee rule, verifies and refunds payments and gets
route-wise paid/unpaid lists and semester reports. Bus staff check passes on the bus and report students
riding without one.

Built with **Python 3.12, Flask, SQLite and plain HTML/CSS/JS** (Jinja templates, no CSS framework).
No real money is involved anywhere; the payment gateway is a mock.

---

## 1. Getting started

### 1.1 What you need (install once)

| Tool | Where to get it | Check it works |
|---|---|---|
| **Python 3.10 or newer** | https://www.python.org/downloads/ (on Windows tick **"Add python.exe to PATH"** in the installer) | `python --version` |
| **Git** | https://git-scm.com/downloads | `git --version` |
| A browser | Chrome, Edge or Firefox | |

On macOS/Linux use `python3` wherever this guide says `python`.

### 1.2 Get the code (first time only)

Open a terminal (Command Prompt / PowerShell on Windows, Terminal on Mac), go to the folder where you
keep projects, and clone the repository:

```bash
git clone https://github.com/Sidra1717/Transport-Fee-Payment-System.git
cd Transport-Fee-Payment-System
```

No Git? On the GitHub page click **Code -> Download ZIP**, extract it and open a terminal inside the
extracted folder. (You won't be able to `git pull` updates this way.)

### 1.3 Set up Python packages (first time only)

**Windows**

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`.venv` is a private folder of packages for this project only. When it's active, your terminal prompt
starts with `(.venv)`.

### 1.4 Run the application

```bash
python run.py
```

You'll see:

```
First run: loading demo data...
Running on http://127.0.0.1:5000  (Ctrl+C to stop)
```

Open **http://127.0.0.1:5000** in your browser and log in with one of the demo accounts below.
On the first run the database (`instance/transport.db`) is created and filled with demo routes, stops,
buses and about 24 students, so there is something to look at straight away.

Press **Ctrl+C** in the terminal to stop the server.

### 1.5 Running it again later

Every time you come back, you only need:

```bash
cd Transport-Fee-Payment-System
.venv\Scripts\activate          # Windows   (macOS/Linux: source .venv/bin/activate)
python run.py
```

### 1.6 Getting the latest changes (pull)

When a teammate has pushed new work, update your copy:

```bash
cd Transport-Fee-Payment-System
git pull
.venv\Scripts\activate          # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt  # only matters if requirements.txt changed, safe to run anyway
python run.py
```

If the database tables changed in the update, delete the `instance` folder once so it is rebuilt with
fresh demo data:

```bash
# Windows
rmdir /s /q instance
# macOS / Linux
rm -rf instance
```

### 1.7 Pushing your own work (team members)

Each member should commit their own work so the history shows who did what.

```bash
git pull                                   # always start from the latest version
# ... make your changes, run the tests ...
python -m pytest
git add .
git commit -m "Short description of what you changed"
git push
```

If `git push` is rejected because someone pushed first, run `git pull`, fix any conflicts it reports,
then `git push` again. The repository owner must add each member as a collaborator
(GitHub -> Settings -> Collaborators) before they can push.

Never commit the `instance/`, `.venv/` or `backups/` folders; `.gitignore` already skips them.

### 1.8 Common problems

| Problem | Fix |
|---|---|
| `'python' is not recognized` | Reinstall Python and tick "Add to PATH", or use `py` instead of `python` on Windows |
| PowerShell says running scripts is disabled when activating | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or use Command Prompt |
| `ModuleNotFoundError: No module named 'flask'` | The venv isn't active or packages aren't installed: activate it, then `pip install -r requirements.txt` |
| `Address already in use` / port 5000 busy | `python run.py --port 5050` and open http://127.0.0.1:5050 |
| "Too many failed attempts" while testing | Wait 15 minutes, or stop the server, delete `instance/` and start again |
| "Form expired" page | The server was restarted while the page was open: go back and refresh |
| Things look broken after `git pull` | Delete `instance/` (see 1.6) and `pip install -r requirements.txt` |

### 1.9 Other run options

| Command | What it does |
|---|---|
| `python run.py` | Runs on port 5000 using waitress (multi-threaded) |
| `python run.py --debug` | Flask dev server with auto-reload |
| `python run.py --port 8080 --host 0.0.0.0` | Different port / reachable from phones on the same Wi-Fi |
| `python run.py --no-seed` | Start with an empty database |
| `python -m flask --app run reconcile` | Ask the gateway about payments stuck in "processing" |
| `python -m flask --app run backup` | Copy the database to `backups/` |

To start over, stop the server and delete the `instance` folder.

### 1.10 Demo accounts

| Role | Login | Password | Notes |
|---|---|---|---|
| Student | `23K-0412` | `Student@123` | Paid, has an active pass on R-01 |
| Student | `23K-0523` | `Student@123` | Picked a route but hasn't paid |
| Student | `23K-1189` | `Student@123` | Hasn't picked a route yet |
| Transport office | `TO-01` | `Staff@123` | |
| Bus staff | `BS-01` | `Staff@123` | |

You can also sign up as a new student with any roll number in the format `23K-0412`.

### 1.11 Sandbox payment numbers

| Number | Result |
|---|---|
| `4242 4242 4242 4242` | Card approved |
| `4000 0000 0000 0002` | Card declined |
| `4000 0000 0000 9995` | Bank takes the money, then times out (confirms ~20 s later) |
| `4000 0000 0000 0119` | Bank times out, then reverses the deduction |
| Wallet `03001234567` | Approved (any normal number) |
| Wallet ending `9999` | Declined, low balance |
| Wallet ending `0408` | Times out after deducting |

Any future expiry (e.g. `12/30`) and any 3-digit CVV.

---

## 2. Running the tests

```bash
python -m pytest            # 44 tests, about 45 s
python -m pytest -v         # list every test case by name
```

The tests use a fake clock, so late fees, quote expiry and expired passes are tested without waiting.
All nine scenarios from section 4 of the assignment are covered:

| Scenario | Tests |
|---|---|
| 1 Pay before due date | `test_tc01_*` |
| 2 Pay after due date | `test_tc02_*` |
| 3 Gateway timeout after deducting (constraint A) | `test_tc03_*` |
| 4 Double click on Pay | `test_tc04_*` (sequential, 5 parallel threads, and over HTTP) |
| 5 Route change mid-semester (constraint B) | `test_tc05_*` |
| 6 Expired / fake / other-route pass | `test_tc06_*` |
| 7 Bad login, lockout | `test_tc07_*` |
| 8 Fee changed while paying | `test_tc08_*` |
| 9 200 students paying | `test_tc09_*` and `load_test.py` |

### Load test (scenario 9)

With the server running in one terminal:

```bash
python load_test.py --url http://127.0.0.1:5000 --students 200 --concurrency 40
```

Each simulated student signs up, chooses a route, opens the pay page, pays and opens the dashboard.
Results are printed and saved to `load_test_results.txt`. Our run on a normal laptop (saved in
`docs/evidence/load_test_results.txt`): 200/200 payments completed, no errors, 1,400 requests in 8.8 s,
median response 0.14 s, 95th percentile 0.68 s overall and 0.92 s for the payment step (which includes
a simulated 0.4 s bank delay).

---

## 3. How the two constraints are handled

### A. Gateway takes the money but times out

1. Opening the pay page creates a **quote**: a payment row with status `quoted`, a unique reference
   (e.g. `TF-261126-3A9F01C2`) and a fixed amount.
2. Pressing Pay changes the row from `quoted` to `processing` with
   `UPDATE ... WHERE id = ? AND status = 'quoted'`. Only one request can do this, so a double click
   or a second tab gets nothing to do and is sent to the status page.
3. A partial unique index (`ux_one_live_payment`) means the database itself refuses two
   `processing`/`paid` payments for the same registration.
4. The reference goes to the gateway as an idempotency key. If the same reference is sent again,
   the gateway returns the original result instead of charging again.
5. On a timeout we don't guess. The payment stays `processing` and the student is told not to pay again.
   `reconcile()` asks the gateway what happened (when the student's status page refreshes, from the office
   Payments screen, or with `flask --app run reconcile`):
   - gateway says captured: mark **paid** and issue the pass
   - gateway says reversed/declined: mark **failed** (no money taken, student can try again)
   - gateway has no record after 2 minutes: mark **failed**, the request never reached the bank

A payment is only ever marked paid after the gateway confirms the capture.

### B. Route change in the middle of the semester

`difference = (new route fee - old route fee) x days left / days in semester`, rounded to the nearest Rs 10.

- **Costs more:** a new registration is created with a payment for the difference. The old pass keeps
  working until that's paid. When it's paid, in one database transaction, the old registration is marked
  `superseded`, the old pass is revoked and a new pass is issued for the new route.
- **Costs less:** the switch happens straight away (old pass revoked, new one issued) and a refund for the
  difference is queued for the office to send back to the original payment method.
- **Same route, different stop:** only the stop is updated, no money, same pass.

### Fee changed while a student is paying (scenario 8)

The amount in the quote is held for **15 minutes**. If the office changes the fee during that time, the
student still pays the quoted amount. After 15 minutes the quote expires and the next one uses the new fee.
The same rule applies to the late fee: it's worked out when the quote is made.

### Pass checking

Pass codes look like `TP-VLAUK3D2-RAPZ`. The last four characters are an HMAC signature of the rest,
made with a server-side key, so a made-up code fails before the database is even checked. The bus staff
screen rejects with a clear reason: not genuine, not found, cancelled (with the date and reason, e.g.
route changed), expired, or wrong route (says which route the pass is for and which route the bus runs).
The QR code on the pass opens the staff check page directly, so staff can scan it with their phone camera.

---

## 4. Project structure

```
run.py                      start the server
load_test.py                HTTP load test (scenario 9)
requirements.txt
transport/
  __init__.py               create_app(): wires config, database, clock and gateway
  config.py                 settings (quote time, lockout limits, gateway delay...)
  clock.py                  Clock / SystemClock / FixedClock (tests control time)
  database.py               Database class + transaction() helper
  schema.sql                all tables and indexes
  models.py                 domain classes: User -> Student / OfficeStaff / BusStaff,
                            Semester, Route, Stop, Bus, Registration, Payment, BusPass, Refund
  repositories.py           all SQL, one repository class per table
  seed.py                   demo data (goes through the real services)
  cli.py                    flask seed / flask reconcile
  services/
    fee_calculator.py       late fee + route change difference
    payment_gateway.py      PaymentGateway (abstract), MockPaymentGateway,
                            PaymentInstrument -> CardPayment / WalletPayment / RaastPayment
    payment_service.py      quotes, submit, reconcile, verify (constraint A)
    enrollment_service.py   choose route, activate after payment
    route_change_service.py constraint B
    pass_service.py         issue, revoke and check passes
    refund_service.py       route-change refunds, cancel and refund
    report_service.py       dashboard numbers, route lists, defaulters, collection
    auth_service.py         sign up, login, LoginThrottle
  web/                      Flask blueprints: auth, student, office, staff
  templates/                Jinja HTML templates
  static/                   style.css, app.js, icon
tests/                      pytest test cases
```

The layers only call downward: **web -> services -> repositories -> database**. The web layer has no SQL,
and the services don't touch Flask, which is why the tests can call the services directly.

OOP concepts used, for the viva:

- **Inheritance:** `Student`, `OfficeStaff` and `BusStaff` extend `User`; `SystemClock` and `FixedClock` extend `Clock`.
- **Abstraction:** `PaymentGateway` and `PaymentInstrument` are abstract base classes (`abc.ABC`).
- **Polymorphism:** `PaymentService.submit()` takes any `PaymentInstrument` and calls `validate()`, `masked()`
  and `sandbox_outcome()` without knowing whether it's a card, wallet or Raast. `User.from_row()` builds the
  right subclass, and each one has its own `home_endpoint`.
- **Encapsulation:** each repository hides its SQL; `LoginThrottle` hides how attempts are counted.
- **Composition / dependency injection:** services get their repositories, clock and gateway through the
  constructor (`Services` class builds them), so tests can pass a fake clock or a slower gateway.

---

## 5. Documents (D1-D7)

| File | Deliverable |
|---|---|
| `docs/pdf/D1_Project_Plan.pdf` | D1 Project Plan |
| `docs/pdf/D2_SRS.pdf` | D2 Software Requirements Specification |
| `docs/pdf/D3_Design.pdf` | D3 Design Document |
| `docs/pdf/D4_Code_README.pdf` | D4 Code + README summary |
| `docs/pdf/D5_Test_Report.pdf` | D5 Test Report |
| `docs/pdf/D6_Deployment_User_Guide.pdf` | D6 Deployment & User Guide |
| `docs/pdf/D7_Maintenance_Plan.pdf` | D7 Maintenance Plan |
| `docs/pdf/Contribution_Sheet.pdf` | Contribution sheet + AI use note |

The Markdown sources are in `docs/src/`. To change names on the cover pages, edit
`docs/group_info.json` and run `python docs/build_docs.py` (needs `pip install markdown` and Edge or Chrome).
Screenshots used as test evidence are in `docs/screenshots/`, and raw test output is in `docs/evidence/`.

---

## 6. Security notes

- Passwords are hashed with Werkzeug (scrypt). Plain passwords are never stored.
- The login error is the same for an unknown roll number and a wrong password, and takes about the same
  time (a dummy hash is checked). After 5 failures an ID is locked for 15 minutes; an IP address is
  locked after 20. Unknown IDs get locked too, so the lock message can't be used to find real accounts.
- Every form has a CSRF token. Session cookies are HttpOnly and SameSite=Lax.
- Role checks on every page (`@login_required("office")` etc.). Students can only see their own payments.
- Card numbers and CVVs are never stored. Only a masked value like `Card **** 4242` is saved.
- For a real deployment set `SECRET_KEY` and `PASS_SIGNING_KEY` environment variables.

---

## 7. AI use

<!-- Fill this in honestly before submitting, as the assignment rules require. Example:
"We used an AI assistant to help write parts of the code and tests; we reviewed,
ran and modified everything and can explain all of it." -->
