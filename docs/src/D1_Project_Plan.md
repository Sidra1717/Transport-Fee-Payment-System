---
title: D1 Project Plan
subtitle: Campus Transport Fee Payment System
phase: Phase 1 - Planning
---

## 1. Problem statement

FAST-NUCES Karachi runs point buses on several routes across the city. Today the transport fee is handled
on paper. A student collects a bank challan from the transport office, pays at the bank and brings back a
stamped copy. Staff check that copy against a register before issuing a transport card.

This causes four problems every semester:

1. **Long queues** at the transport office and the bank in the first weeks of the semester.
2. **Lost challans**, so students have to prove a payment they made.
3. **Disputes over late fees**, because the rule is applied by hand and there is no timestamped record of
   when the student paid.
4. **No quick view of who has paid.** Nobody can quickly see which students on a route have paid, so bus
   staff cannot easily tell whether someone riding the bus is entitled to.

We will build a web system that lets students pay the transport fee online and gives the transport office
and bus staff the tools to manage routes, fees, verification and passes.

## 2. Objectives

| # | Objective | How we will know it is met |
|---|---|---|
| O1 | Students can register for a route and pay online without visiting the office | Full flow (sign up to bus pass) works in the demo in under 3 minutes |
| O2 | Late fees are applied automatically and consistently | Late fee is calculated from the office's rule; tests TC-02/TC-02b pass |
| O3 | A student is never charged twice and never marked paid without the money | Test scenarios 3 and 4 pass (constraint A) |
| O4 | Route changes are settled fairly and the old pass stops working | Test scenario 5 passes (constraint B) |
| O5 | Office can see paid/unpaid students per route and semester reports at any time | Route lists, collection report and defaulters list available and exportable |
| O6 | Bus staff can check a pass in a few seconds on a phone | Pass check returns a clear valid/rejected result with reason |

## 3. Scope

### In scope

- **Student:** sign up / log in with roll number; choose route and pickup stop; see the fee, due date and
  any late fee; pay online (simulated); e-receipt and digital bus pass with QR code; payment history;
  change route or stop mid-semester.
- **Transport office:** add/edit routes, stops, buses and fees; set semester dates, due date and late-fee
  rule; verify payments against the gateway; check payments stuck at the bank; process refunds; cancel a
  student's transport; route-wise paid/unpaid lists; semester collection and defaulter reports (screen,
  print and CSV); view reports from bus staff.
- **Bus staff:** select the bus they are on; check a pass by QR scan or code; report a student riding
  without a valid pass.
- **Payments:** a mock payment gateway supporting card, mobile wallet (JazzCash/Easypaisa) and Raast QR,
  including simulated declines, timeouts and reversals. **No real money.**
- Constraint A (timeout after deduction) and constraint B (mid-semester route change).
- Automated tests, load test, deployment instructions, user guide and maintenance plan.

### Out of scope

- Connection to a real bank, payment gateway or Raast. Only the mock gateway is used.
- Live GPS tracking of buses and bus timings.
- SMS / email notifications (listed as a future improvement in D7).
- Integration with the university's Flex/LMS student database (students sign up themselves).
- Native Android/iOS apps; the web app is mobile-friendly instead.
- Bus scheduling, driver salaries, fuel and maintenance records.
- Hostel or staff transport.

## 4. Stakeholders

| Stakeholder | Interest / need | Involvement |
|---|---|---|
| Students using point buses | Pay quickly, no queues, proof of payment, clear late fee | Main users; surveyed during requirements (D2) |
| Transport office staff | Fewer queues, reliable records, quick reports, fewer disputes | Users; interviewed during requirements |
| Bus staff (drivers / conductors) | Simple way to tell who is allowed on the bus | Users of the pass check screen |
| University finance / accounts | Accurate collection totals per semester | Receive the collection report |
| University administration | Lower admin work, better service | Sponsor (in a real deployment) |
| Course instructor | Complete SDLC with all deliverables | Evaluator |
| Project team | Deliver a working system and documents on time | Developers |

## 5. Feasibility study

### 5.1 Technical feasibility

The system is a standard web application: forms, a relational database and a payment step.

- The team already knows **Python** from earlier courses and is using it in this OOP-focused course.
  **Flask** is a small framework that is easy to learn in a week.
- **SQLite** comes with Python and needs no server, which keeps setup to one command.
- The hard parts are constraint A (timeouts) and constraint B (route change). Both can be solved with
  normal database features: transactions, conditional updates and unique indexes. No special technology
  is needed.
- A mock gateway removes the dependency on a real bank's sandbox approval.
- The server will run on any laptop, so demo and viva do not depend on internet access.

**Conclusion: technically feasible.**

### 5.2 Economic feasibility

| Item | Cost |
|---|---|
| Python, Flask, SQLite, qrcode, waitress, pytest | Free, open source |
| GitHub repository | Free |
| Development machines | Team's own laptops |
| Hosting for demo (optional: PythonAnywhere / Render free tier) | Free |
| Payment gateway | Mock, free |
| **Total** | **Rs 0** |

For a real deployment, the main costs would be the payment gateway's transaction charges and a small
server. These are far lower than the staff time spent checking challans by hand every semester.
Benefits include less staff time at the start of each semester, no printed challans and fewer disputes.

**Conclusion: economically feasible.**

### 5.3 Operational feasibility

- Almost all students already pay for other things with cards, JazzCash/Easypaisa or banking apps, so
  paying online is familiar.
- The office keeps control: it still sets fees and rules, verifies payments and handles refunds. The system
  only removes the paper work.
- Bus staff need just a phone with a browser; the check screen has one input and one button.
- The system works on mobile screens, so no computer lab or app install is needed.
- Risk: some staff may not be comfortable with computers. We address this with a short user guide (D6)
  and very simple screens.

**Conclusion: operationally feasible.**

### 5.4 Schedule feasibility

The work fits into about six weeks with 3-4 members working in parallel on separate modules (see the
Gantt chart). The core payment flow is built first so testing can start early.

## 6. Process model

We follow the **SDLC phases** required by the assignment (planning, requirements, design, development,
testing, deployment, maintenance). Development is done in short **iterations**, one module at a time:
payments, then student screens, then office screens, then bus staff. This lets us test each part as it is
finished instead of testing everything at the end. All code is kept in GitHub, and each member commits
their own work.

## 7. Team and responsibilities

{{MEMBERS_TABLE}}

## 8. Gantt chart

{{GANTT}}

## 9. Risks and mitigation

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | Payment edge cases (timeouts, double clicks) handled wrongly, leading to double charges or a false "paid" status | Medium | High | Design for constraint A first; quote + conditional update + unique index + idempotency key; dedicated automated tests (TC-03, TC-04) |
| R2 | A team member is unavailable (illness, other exams) | Medium | High | Every module has a second member who reviews it; code in GitHub; tasks small enough to reassign |
| R3 | Requirements misunderstood (e.g. late-fee rule, route change rule) | Medium | Medium | Survey students and interview transport staff early; write acceptance criteria; confirm unclear rules with the instructor |
| R4 | Concurrent users at the start of semester make the system slow or lock the database | Medium | Medium | SQLite WAL mode and short transactions; load test with 200 students (scenario 9) before submission |
| R5 | Security problems (password leaks, fake passes, students seeing others' data) | Low | High | Hashed passwords, login lockout, CSRF tokens, role checks, HMAC-signed pass codes; tests for each |
| R6 | Scope creep (GPS tracking, SMS, mobile apps) delays the core features | Medium | Medium | Clear out-of-scope list (section 3); extra ideas go into "future improvements" in D7 |
| R7 | Merge conflicts or lost work in Git | Medium | Low | Separate files per module; pull before push; small frequent commits |
| R8 | Demo fails on the day (no internet, laptop issues) | Low | High | System runs fully offline from the README; demo data loads automatically; recorded demo video as backup |

## 10. Milestones

| Milestone | Deliverables | Target |
|---|---|---|
| M1 Proposal | D1 Project Plan | End of week 1 |
| M2 Analysis & design | D2 SRS, D3 Design Document | End of week 3 |
| M3 Final | D4 Code + README, D5 Test Report, D6 Deployment & User Guide, D7 Maintenance Plan, demo video | End of week 6 |
| Viva & demo | Live system | As scheduled |
