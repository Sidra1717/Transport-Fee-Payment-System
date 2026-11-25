---
title: D7 Maintenance Plan
subtitle: Campus Transport Fee Payment System
phase: Phase 7 - Maintenance
---

## 1. Types of maintenance

| Type | Meaning | Examples in this system |
|---|---|---|
| **Corrective** | Fixing faults found after release | A payment stuck in "processing", a wrong total in a report, a layout bug on a phone |
| **Adaptive** | Changing the system because its environment changes | Fee change next semester, new route, switching from the mock to a real gateway, Python/Flask upgrades |
| **Perfective** | Improving or adding features users ask for | SMS reminders, faster reports, better pass scanner |
| **Preventive** | Changes that stop future problems | Backups, dependency security updates, more tests, log monitoring, database integrity checks |

## 2. Handling bug reports (corrective)

**How reports come in**
- Students and staff use a *Report a problem* form or email to the transport office. The office forwards
  each one to the team as a **GitHub Issue** using a template: what happened, what was expected, roll
  number or payment reference, time, screenshot, browser/phone.
- Payment problems always include the payment reference (e.g. `TF-261126-3A9F01C2`), which identifies the
  record in both our database and the gateway.

**Process**

```mermaid
flowchart LR
  A[Report received] --> B[GitHub Issue created<br/>label: bug]
  B --> C{Triage within 1 working day}
  C -->|P1 money / access| D[Fix same day<br/>hotfix branch]
  C -->|P2 feature broken| E[Fix within 3 days]
  C -->|P3 cosmetic| F[Next planned release]
  D & E & F --> G[Write a failing test first]
  G --> H[Fix, run full test suite]
  H --> I[Review by second member]
  I --> J[Deploy, close issue,<br/>note in bug log]
```

| Priority | Definition | Target |
|---|---|---|
| P1 | Money wrong (double charge, paid but no pass), nobody can log in or pay | Workaround within 2 h, fix same day |
| P2 | A feature does not work but there is a workaround | 3 working days |
| P3 | Cosmetic / wording | Next release |

**Built-in tools for payment problems:** the office *Payments* screen shows the status, gateway transaction
id and verify notes for every payment. *Check status* or `flask reconcile` resolves payments stuck after a
timeout. The mock/real gateway ledger is the source of truth for whether money moved.

## 3. Fee change next semester (adaptive)

No code change is needed.

1. Office: **Semester -> Start a new semester**. Enter the name, dates, due date and late-fee rule.
   It becomes the current semester; the old semester's data stays for its reports.
2. Office: **Routes & fees -> Edit** each route and enter the new fee.
3. Students register again for the new semester and see the new fees.

Rules that protect students during a change:
- A fee change during an open semester only affects **new** quotes. Anyone on the payment page keeps
  their quoted amount for 15 minutes (documented rule, test TC-08).
- Students who already paid are not charged again or refunded automatically. If the university decides to
  apply a change retroactively, that becomes a planned adaptive change with its own tests.

*Possible improvement:* store fees per semester (a `route_fees` table) so history shows the fee each
semester. Today the fee actually paid is always kept on each payment (`route_fee`, `amount`), so receipts
and reports stay correct.

## 4. Adding a new route (adaptive)

No code change needed:

1. **Routes & fees -> Add route**: code (e.g. `R-07`), area name, fee.
2. Add stops in pickup order with times.
3. Add the bus(es) that run it, so bus staff can select them.
4. The route appears to students immediately. To prepare it in advance, set it to *Hidden* and switch it on later.

Removing a route: set it to *Hidden*. Stops used by registrations cannot be deleted, which keeps history
intact.

## 5. Backups (preventive)

| What | How | When | Kept |
|---|---|---|---|
| Database | `python -m flask --app run backup` (uses SQLite's online backup API, safe while running) | Daily at 11 pm (Windows Task Scheduler / cron) and before every upgrade | Last 14 daily copies in `backups/` |
| Weekly off-site copy | Copy latest backup to university Google Drive / OneDrive | Weekly | 8 weeks |
| Code | GitHub repository | Every commit | Full history |

**Restore:** stop the server, copy the chosen `backups/transport-YYYYMMDD-HHMMSS.db` to
`instance/transport.db`, start the server, then run `flask reconcile` so any payments made since the
backup are checked against the gateway. Restoring is tested **once per semester** on a spare machine.

cron example: `0 23 * * * cd /srv/transport && .venv/bin/python -m flask --app run backup`

## 6. Security updates (preventive / adaptive)

- **Dependencies:** versions are pinned in `requirements.txt`. Once a month run `pip list --outdated` and
  `pip-audit`; apply security releases of Flask, Werkzeug, Jinja2 and waitress after the test suite
  passes. GitHub Dependabot alerts are switched on for the repository.
- **Python:** move to new minor versions within a semester break; stay on a supported version.
- **Secrets:** `SECRET_KEY` and `PASS_SIGNING_KEY` come from environment variables, never from Git. Rotate
  them at the start of each semester. Rotating the pass key invalidates old passes, which is fine because
  they expire with the semester anyway.
- **Accounts:** staff accounts of people who leave are deactivated (`is_active = 0`) the same day.
- **HTTPS** is required in any real deployment (free certificate via the host or Let's Encrypt).
- **Review** login lockout logs and bus incident reports for unusual patterns each month.

## 7. Maintenance plan summary

| Activity | Type | Frequency / trigger | Owner |
|---|---|---|---|
| Fix reported bugs | Corrective | As reported (P1-P3 targets) | Module owner |
| Resolve stuck payments | Corrective | Daily during first 2 weeks of semester, then weekly | Transport office (button) |
| New semester, fee change | Adaptive | Each semester | Transport office |
| New / changed route | Adaptive | When needed | Transport office |
| Switch to a real payment gateway | Adaptive | If adopted by the university | Dev team (new `PaymentGateway` subclass) |
| Python / Flask upgrades | Adaptive / preventive | Semester break | Dev team |
| Dependency security patches | Preventive | Monthly | Dev team |
| Database backup | Preventive | Daily + before upgrades | Automated |
| Restore test | Preventive | Each semester | Dev team |
| Add tests for every fixed bug | Preventive | Every fix | Developer fixing it |
| Usability improvements from feedback | Perfective | Each semester | Dev team |
| Future improvements (below) | Perfective | Planned releases | Dev team |

## 8. Three future improvements (perfective)

1. **SMS / email reminders and notifications.** Remind registered-but-unpaid students 3 days and 1 day
   before the due date, send the receipt by email, and tell students on a route when the bus is late.
   This reduces late fees and defaulters. It needs a notification service class and a scheduled job.
2. **Real payment gateway and university system integration.** Implement a `PaymentGateway` subclass for a
   real provider's sandbox (e.g. a bank's Raast or a card gateway), with webhooks so payments are confirmed
   without the student refreshing. Import the student list from Flex so roll numbers are verified at
   sign-up.
3. **Offline pass checking and seat capacity.** Let the bus staff screen download the day's valid pass
   list for its route, so checks work without mobile data. Signed codes already allow a basic offline
   genuineness check. Also use bus capacity to stop registrations when a route is full and show a waiting
   list.

Other ideas: instalment payments, Urdu interface, a live bus location map, and analytics on how many
students use each stop.
