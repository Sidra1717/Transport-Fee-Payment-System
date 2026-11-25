---
title: D6 Deployment & User Guide
subtitle: Campus Transport Fee Payment System
phase: Phase 6 - Deployment
---

## Part A - Deployment

### A1. Requirements
- Python **3.10 or newer** (tested on 3.12). Check with `python --version`.
- Git (or download the repository as a ZIP from GitHub).
- About 50 MB of disk space. No database server is needed (SQLite is built into Python).

### A2. Local deployment, step by step

**Windows (Command Prompt or PowerShell)**

```bat
git clone {{GITHUB}}.git
cd Transport-Fee-Payment-System
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

**macOS / Linux**

```bash
git clone {{GITHUB}}.git
cd Transport-Fee-Payment-System
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

You should see:

```
First run: loading demo data...
Running on http://127.0.0.1:5000  (Ctrl+C to stop)
```

Open **http://127.0.0.1:5000** in a browser. The database file `instance/transport.db` is created on the
first run with demo routes, buses, staff and students.

### A3. Using phones on the same Wi-Fi (for the bus staff demo)

```bash
python run.py --host 0.0.0.0 --port 5000
```

Find the laptop's IP address (`ipconfig` on Windows, e.g. `192.168.1.20`) and open
`http://192.168.1.20:5000` on the phone. If Windows Firewall asks, allow Python on private networks.
QR codes on passes then point to this address, so bus staff can scan them with the phone camera.

### A4. Configuration (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | development value | Signs session cookies. **Set a long random value in any real deployment.** |
| `PASS_SIGNING_KEY` | development value | Signs bus pass codes. Set a long random value; changing it invalidates existing passes. |
| `DATABASE` | `instance/transport.db` | Path of the SQLite file |
| `MOCK_GATEWAY_DELAY` | `0.4` | Seconds the mock bank takes per charge |
| `MOCK_SETTLE_SECONDS` | `20` | How long a "timed out" payment takes to be confirmed or reversed |

### A5. Useful commands

| Command | What it does |
|---|---|
| `python run.py --debug` | Development server with auto reload |
| `python run.py --no-seed` | Start without demo data (then create the first semester from the office screen) |
| `python -m flask --app run reconcile` | Check all payments waiting for the bank |
| `python -m flask --app run backup` | Copy the database to `backups/` (keeps the last 14) |
| `python -m pytest` | Run the 44 automated tests |
| `python load_test.py` | Load test with 200 students (server must be running) |

To reset everything, stop the server and delete the `instance` folder.

### A6. Optional: free hosting on PythonAnywhere

1. Create a free account at pythonanywhere.com and open a **Bash console**.
2. `git clone {{GITHUB}}.git` then `cd Transport-Fee-Payment-System`.
3. `mkvirtualenv tf --python=python3.10` then `pip install -r requirements.txt`.
4. `python -c "from run import app; from transport.seed import seed_demo_data; seed_demo_data(app)"` to load demo data.
5. **Web** tab -> Add a new web app -> Manual configuration -> Python 3.10. Set the virtualenv to `tf`.
6. Edit the WSGI file so it contains:
   ```python
   import sys, os
   sys.path.insert(0, "/home/<username>/Transport-Fee-Payment-System")
   os.environ["SECRET_KEY"] = "<long random text>"
   os.environ["PASS_SIGNING_KEY"] = "<another long random text>"
   from run import app as application
   ```
7. Add a static files mapping: URL `/static/` -> `/home/<username>/Transport-Fee-Payment-System/transport/static`.
8. Click **Reload**. The site is at `https://<username>.pythonanywhere.com`.

### A7. Troubleshooting

| Problem | Fix |
|---|---|
| `python` not found | Install Python from python.org and tick "Add to PATH", or use `py` on Windows |
| `Address already in use` | Another program uses port 5000: `python run.py --port 5050` |
| Activation blocked in PowerShell | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, or use Command Prompt |
| "Form expired" message | The page was open too long or the server restarted; go back and refresh |
| Locked out during demo | Wait 15 minutes or delete `instance/` and restart |

---

## Part B - User guide

### B1. Student

**1. Create an account.** On the login page click *Create an account*. Enter your roll number (e.g.
`23K-0412`), name, email, mobile and a password with letters and numbers.

{{IMG:02_signup_errors.png|Sign-up form showing validation messages}}

**2. Choose your route and stop.** Pick the route closest to you. Its stops and pickup times appear; pick
your stop and press *Continue to payment*. You can change this until you pay.

{{IMG:03_choose_route.png|Choosing a route and pickup stop}}

**3. Pay.** The right side shows the semester fee, any late fee and the total. This amount is held for 15
minutes. Choose *Card*, *JazzCash / Easypaisa* or *Raast QR* and pay. (Sandbox: use card
`4242 4242 4242 4242`, any future expiry, any CVV.)

{{IMG:04_checkout.png|Payment page}}

**4. Done.** You see *Payment received*, with links to your receipt and bus pass.

{{IMG:05_payment_received.png|Payment received}}

If the bank is slow you will see *Confirming with your bank*. **Do not pay again.** The page updates by
itself, and you will never be charged twice.

{{IMG:10_timeout_confirming.png|Waiting for the bank to confirm}}

**5. Receipt.** *Payment history -> Receipt*, or the link after paying. Use *Print / save as PDF* to keep a copy.

{{IMG:06_receipt.png|E-receipt}}

**6. Bus pass.** *My pass* shows your pass. Show it to the bus staff when you board. The moving clock
shows it is live.

{{IMG:07_bus_pass_phone.png|Bus pass on a phone|narrow}}

**7. Change route or stop.** *Route -> Change route or stop*. Each route shows what you would pay or get
back for the rest of the semester. If it costs more, your old pass works until you pay the difference. If
it costs less, you move at once and the office sends you a refund.

{{IMG:13_change_route_options.png|Changing route mid-semester}}

**8. Payment history.** Shows all payments, refunds and passes.

### B2. Transport office

Log in with your staff ID (demo: `TO-01`).

**Overview.** Totals for the current semester, paid/unpaid per route, and alerts for payments waiting
for the bank, refunds to send and reports from buses.

{{IMG:30_office_dashboard.png|Office overview}}

**Routes & fees.** Add a route (code, name, semester fee), then add its stops in order with pickup times
and the buses that run it. Changing a fee affects only new payments; students already on the payment page
keep their quoted amount for up to 15 minutes. Set a route to *Hidden* to stop new registrations.

{{IMG:34_office_route_edit.png|Editing a route, its stops and buses}}

**Semester.** Set the start, due and end dates and the late-fee rule: none, a flat amount, or an amount per
day with an optional maximum. *Start a new semester* at the beginning of each term; old data stays for
reports.

{{IMG:39_office_semester_rule.png|Semester dates and late-fee rule}}

**Payments.** Search by roll number, name or reference, and filter by status or route.
- *Verify* compares a paid payment with the gateway's record and marks it verified, or shows the mismatch.
- *Check status* (or *Check all pending with gateway*) asks the bank about payments that timed out.

{{IMG:32_office_verified.png|Verifying payments}}

**Refunds.** Route-change refunds wait here; press *Send refund*. To cancel a student's transport
completely and refund them, open *Students*, find the student and use *Cancel and refund*. Their pass
stops working immediately.

{{IMG:38_office_refund_pending.png|Pending refunds}}

**Route lists.** Pick a route to see who has paid and who hasn't, with stop and mobile number.
*Download CSV* or *Print* for the bus staff.

{{IMG:33_office_roster.png|Route-wise paid / unpaid list}}

**Reports.** Collection per route (paid, unpaid, collected, late fees, refunds, net) and the defaulter
list after the due date, with the amount each student owes today. Both download as CSV.

{{IMG:42_office_report_defaulters.png|Semester report and defaulters}}

**Bus reports.** Students reported by bus staff. Mark each as dealt with after following up.

### B3. Bus staff

Log in on your phone with your staff ID (demo: `BS-01`).

1. **Select your bus** at the top (once per shift).
2. **Scan the student's QR code** with the phone camera (it opens the check page), or type the code under it,
   and press *Check pass*.
3. **Green VALID**: the student may board; check the name matches their university card.
   **Red REJECTED**: the reason is shown (not genuine, cancelled, expired, or for another route).

{{IMG:18_check_new_pass_valid_phone.png|Valid pass|narrow}}
{{IMG:20_check_wrong_route_phone.png|Pass for another route|narrow}}

4. **Report a student.** After a rejected check press *Report this student*; roll number, code and
   reason are filled in. For a student with no pass at all, use *Report student* in the menu.

{{IMG:21_staff_report_form.png|Reporting a student}}

---

## Part C - Demo video plan (3-5 minutes)

| Time | Who | What to show |
|---|---|---|
| 0:00-0:20 | M1 | Problem in one sentence; the three roles |
| 0:20-1:20 | M2 | Student: sign up, choose route, see fee, pay by card, receipt, pass |
| 1:20-1:55 | M1 | Constraint A: card 4000 0000 0000 9995, "confirming", press Pay again (nothing happens), page turns to paid |
| 1:55-2:40 | M2 | Constraint B: change to a dearer route, pay difference; bus staff checks old pass (rejected) and new pass (valid) |
| 2:40-3:20 | M4 | Bus staff: fake code and wrong-route pass rejected, report student |
| 3:20-4:20 | M3 | Office: change fee, set late-fee rule, verify payment, refund, route list, semester report with defaulters |
| 4:20-4:50 | M3 | Tests: `pytest` 44 passed; load test result |

Record with OBS Studio or the Windows Snipping Tool (screen recording), at 1080p. Upload as an unlisted
YouTube video or to Google Drive, and put the link in `/demo` of the submission ZIP.
