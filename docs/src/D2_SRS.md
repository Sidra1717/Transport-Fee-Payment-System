---
title: D2 Software Requirements Specification
subtitle: Campus Transport Fee Payment System
phase: Phase 2 - Requirements
---

## 1. Introduction

### 1.1 Purpose
This document lists what the Campus Transport Fee Payment System must do (functional requirements) and how
well it must do it (non-functional requirements). The design (D3), the code (D4) and the tests (D5) are all
traced back to the requirement IDs in this document.

### 1.2 Scope
A web system for FAST-NUCES Karachi where students pay the point bus fee online and receive a digital bus
pass. The transport office manages routes, fees and verification, and bus staff check passes. Payments go
through a mock gateway. See D1 section 3 for what is in and out of scope.

### 1.3 Definitions

| Term | Meaning |
|---|---|
| Route | A point bus route, e.g. R-01 Gulshan-e-Iqbal, with a fee per semester |
| Stop | A pickup point on a route, with an approximate pickup time |
| Registration | A student's choice of route and stop for one semester |
| Quote | The amount a student is asked to pay, fixed for 15 minutes |
| Pass | The digital bus pass issued after payment, identified by a signed code (e.g. TP-VLAUK3D2-RAPZ) |
| Reconcile | Asking the gateway what really happened to a payment whose result was unknown |
| Defaulter | A registered student who has not paid after the due date |

### 1.4 User classes

| User | Description | Technical skill |
|---|---|---|
| Student | Any FAST-NUCES Karachi student using point buses | Comfortable with phones and online payments |
| Transport office staff | Manage routes, fees, verification, refunds and reports | Basic computer use |
| Bus staff | Driver/conductor checking passes when students board | Basic phone use |

### 1.5 Operating environment
Any modern browser (Chrome, Edge, Firefox, Safari) on desktop or phone. The server runs Python 3.10+ on
Windows, Linux or macOS.

## 2. Requirements elicitation

### 2.1 Method
- **Student survey:** a short online questionnaire (Google Form) shared in class WhatsApp groups and filled
  by at least 10 students who use, or have used, point buses. Questions are in Appendix A.
- **Transport staff interview:** a 15-20 minute face-to-face interview with a member of the transport
  office, following the guide in Appendix B. Notes were taken by two team members.
- **Document analysis:** the assignment brief and the existing manual process (challan, stamped copy,
  register, transport card).

### 2.2 Evidence
The survey responses (exported CSV / screenshots of the Google Form summary) and the signed interview notes
are attached in **Appendix C**. The table below summarises the results.

> **Team note:** fill in this table and Appendix C with your real responses before submitting. Do not
> invent responses.

| Finding | Responses | Requirement it led to |
|---|---|---|
| Students who waited more than 30 min in a queue to pay or collect a transport card | __ / __ | FR-06, FR-08 |
| Students who have lost a challan or receipt | __ / __ | FR-09, FR-11 |
| Preferred payment method (card / JazzCash / Easypaisa / bank app) | __ / __ / __ / __ | FR-07 |
| Students who have changed route during a semester (or wanted to) | __ / __ | FR-12, FR-13 |
| Students who were unsure how the late fee was calculated | __ / __ | FR-05 |
| Students who would show a pass on their phone instead of a card | __ / __ | FR-10 |
| Staff: biggest problem with the current process | (interview) | FR-17, FR-18 |
| Staff: how late fees are decided today | (interview) | FR-15 |
| Staff: what reports they need each semester | (interview) | FR-18, FR-19 |

## 3. Functional requirements

### 3.1 Student

| ID | Requirement |
|---|---|
| FR-01 | The system shall let a student sign up with roll number (format `23K-0412`), full name, email, mobile number and password. A roll number can only be registered once. |
| FR-02 | The system shall let users log in with roll number (students) or staff ID (staff) and password, and send each role to its own home page. |
| FR-03 | The system shall show the student all active routes with their semester fee, stops and pickup times, and let the student choose one route and one stop. |
| FR-04 | The system shall let a student change the chosen route or stop until it is paid for. |
| FR-05 | The system shall show the student the semester fee, the due date, the late-fee rule and the late fee that applies today, before payment. |
| FR-06 | The system shall let the student pay online with card, mobile wallet (JazzCash/Easypaisa) or Raast QR through the mock gateway. |
| FR-07 | The system shall fix the amount shown on the payment page for 15 minutes (quote), even if the office changes the fee in that time. |
| FR-08 | The system shall never charge a student twice for the same registration and shall never mark a payment as paid unless the gateway has confirmed the money was received (constraint A). |
| FR-09 | The system shall generate an e-receipt for every successful payment, which can be printed or saved as PDF. |
| FR-10 | The system shall issue a digital bus pass with a QR code and a signed pass code as soon as a payment is confirmed. |
| FR-11 | The system shall show the student a history of their payments, refunds and passes. |
| FR-12 | The system shall let a student change route mid-semester, charging or refunding the fee difference for the days left in the semester (constraint B). |
| FR-13 | When a route change takes effect, the system shall cancel the old pass and issue a new pass for the new route. |

### 3.2 Transport office

| ID | Requirement |
|---|---|
| FR-14 | The system shall let the office add and edit routes (code, name, fee, active/hidden), add/edit/remove stops and add/remove buses on a route. |
| FR-15 | The system shall let the office set semester dates, the fee due date and the late-fee rule (none, flat amount, or per day with an optional maximum). |
| FR-16 | The system shall let the office verify a paid payment against the gateway's record and mark it verified or flag a mismatch. |
| FR-17 | The system shall let the office check payments that are waiting for bank confirmation and update them from the gateway. |
| FR-18 | The system shall let the office process pending refunds and cancel a student's transport with a refund of the unrefunded amount. |
| FR-19 | The system shall show route-wise lists of paid and unpaid students for the current semester, downloadable as CSV. |
| FR-20 | The system shall produce a semester report of collection per route (paid, unpaid, collected, late fees, refunds, net) and a list of defaulters, downloadable as CSV. |
| FR-21 | The system shall show the office the reports sent by bus staff and let them mark each one as dealt with. |

### 3.3 Bus staff

| ID | Requirement |
|---|---|
| FR-22 | The system shall let bus staff choose which bus they are on. |
| FR-23 | The system shall let bus staff check a pass by scanning its QR code or typing its code, and show valid or rejected, with a clear reason (not genuine, not found, cancelled, expired, wrong route) and the student's name and roll number where known. |
| FR-24 | The system shall let bus staff report a student riding without a valid pass (bus, reason, roll number, pass code, notes). |

### 3.4 Security and general

| ID | Requirement |
|---|---|
| FR-25 | The system shall show the same message for an unregistered roll number and a wrong password, and shall lock an ID for 15 minutes after 5 failed attempts. |
| FR-26 | The system shall restrict every page to the roles allowed to use it, and students shall only see their own payments and passes. |

## 4. Non-functional requirements

All are measurable; the "measured" column comes from the test report (D5).

| ID | Category | Requirement | How measured | Measured |
|---|---|---|---|---|
| NFR-01 | Performance | With 200 students paying in the first hour (40 at a time), 95% of page requests complete within 2 s and 95% of payment submissions within 3 s (including 0.4 s simulated bank delay). | `load_test.py` | p95 all requests 0.68 s, p95 payment 0.92 s |
| NFR-02 | Performance | Receipt and bus pass are available within 5 s of the gateway confirming payment. | Load test "submit payment" step (includes pass issue) | max 1.5 s |
| NFR-03 | Reliability | 0 double charges and 0 payments marked paid without gateway confirmation across all automated tests, including 5 simultaneous clicks. | TC-03, TC-04 series | 0 / 0 |
| NFR-04 | Reliability | A payment left "processing" by a timeout is resolved (paid or failed) within 2 minutes of the gateway result being available, when the student or office opens the page. | TC-03c, TC-30 | Pass |
| NFR-05 | Security | Passwords stored only as salted hashes; 5 wrong attempts lock an ID for 15 min; 20 lock an IP; every form protected by a CSRF token. | Code review, TC-07, TC-23 | Pass |
| NFR-06 | Security | A pass code that was not issued by the system is rejected 100% of the time (signature check). | TC-06b, TC-06c | Pass |
| NFR-07 | Usability | A new student can go from sign-up to bus pass in 6 screens or fewer, with no help. | Count screens: sign up, choose route, pay, status, pass | 5 screens |
| NFR-08 | Usability | All student and bus staff screens work on a 360 px wide phone screen without horizontal scrolling. | Manual check, screenshots in D5 | Pass |
| NFR-09 | Portability | The system installs and runs from the README in 5 commands or fewer on Windows, macOS or Linux with Python 3.10+. | README | 4 commands |
| NFR-10 | Maintainability | No SQL outside the repository layer; automated test suite runs in under 2 minutes. | Code structure, `pytest` | ~25 s |

## 5. User stories with acceptance criteria

**US-01 Sign up** - *As a student, I want to create an account with my roll number so that I can pay online.*
- Given a valid roll number, name, email, mobile and matching passwords, when I submit, then my account is created and I am taken to route selection.
- Given a roll number that is already registered, then I see "This roll number is already registered".
- Given a roll number not in the format `23K-0412`, then the form shows an error next to the field.

**US-02 Choose route** - *As a student, I want to see all routes with fees and stops so that I can pick the one nearest to me.*
- Each route shows code, name, fee, number of stops and first pickup time.
- Selecting a route shows its stops with times; I must pick one stop to continue.

**US-03 See what I owe** - *As a student, I want to see the fee, due date and late fee before paying so that there are no surprises.*
- The home page shows the due date and the late-fee rule in words.
- If today is after the due date, the payment page shows the late fee as a separate line.

**US-04 Pay online** - *As a student, I want to pay by card, JazzCash/Easypaisa or Raast so that I don't have to go to the bank.*
- After a successful payment I see "Payment received" with links to my receipt and pass.
- If the payment is declined, I see the reason and nothing is charged; I can try again.

**US-05 Not charged twice** - *As a student, if the bank is slow, I want to be sure I won't be charged twice.*
- If the bank times out, I see "Confirming with your bank" and am told not to pay again.
- Pressing Pay twice, or opening the pay page again, does not create a second charge.
- When the bank confirms, the page changes to "Payment received"; if the bank reverses, it says no money was taken.

**US-06 Receipt** - *As a student, I want an e-receipt so that I have proof of payment.*
- The receipt shows receipt number, date and time, my name and roll number, route, stop, amount, late fee and bank transaction ID, and can be printed.

**US-07 Bus pass** - *As a student, I want a pass on my phone so that I can board without a card.*
- The pass shows my name, roll number, route, stop, validity date, QR code and code.
- A live clock moves on the pass so staff can tell it is not a screenshot.

**US-08 Change route** - *As a student who moved house, I want to change my route mid-semester and pay only the fair difference.*
- I see, for every route, how much I would pay or get back before I confirm.
- If the new route costs more, my old pass works until I pay; after paying, the old pass is rejected and the new pass is accepted.
- If it costs less, I am moved immediately and a refund for the unused part is created.

**US-09 Manage routes and fees** - *As transport office staff, I want to add or edit routes, stops and fees.*
- I can add a route, add stops in order with times and add buses.
- Changing a fee shows a message that it applies to new payments only.

**US-10 Late fee rule** - *As transport office staff, I want to set the due date and late-fee rule each semester.*
- I can choose no late fee, a flat amount, or an amount per day with a maximum.
- The screen shows what a student paying today would be charged.

**US-11 Verify and refund** - *As transport office staff, I want to verify payments and send refunds.*
- "Verify" compares the payment with the gateway record and marks it verified or shows the mismatch.
- I can send pending refunds and cancel a student's transport with a refund; their pass stops working immediately.

**US-12 Who has paid** - *As transport office staff, I want route-wise paid/unpaid lists and semester reports.*
- For any route I see paid and unpaid students with stop and mobile number, and can download CSV.
- The semester report shows collection per route with totals and a defaulter list with the amount each owes now.

**US-13 Check pass** - *As bus staff, I want to check a student's pass quickly on my phone.*
- After choosing my bus, scanning or typing the code shows VALID or REJECTED in large text with the reason.
- A pass for another route says which route it is for and which route this bus runs.

**US-14 Report student** - *As bus staff, I want to report a student riding without a valid pass.*
- After a rejected check, "Report this student" opens a form with roll number, code and reason already filled in.
- The report appears in the office's "Bus reports" list.

**US-15 Safe login** - *As a user, I want my account protected from guessing.*
- Wrong roll number and wrong password show the same message.
- After 5 failed attempts the account is locked for 15 minutes.

## 6. Use case diagram

```mermaid
flowchart LR
  Student([Student])
  Office([Transport office])
  Staff([Bus staff])
  GW([Mock payment gateway])

  subgraph System[Campus Transport Fee Payment System]
    UC1((UC-01 Sign up / log in))
    UC2((UC-02 Choose route & stop))
    UC3((UC-03 View fee & late fee))
    UC4((UC-04 Pay fee))
    UC5((UC-05 Get receipt & pass))
    UC6((UC-06 View history))
    UC7((UC-07 Change route))
    UC8((UC-08 Manage routes, stops, fees))
    UC9((UC-09 Set due date & late fee rule))
    UC10((UC-10 Verify payments))
    UC11((UC-11 Refund / cancel))
    UC12((UC-12 Route lists & reports))
    UC13((UC-13 Check pass))
    UC14((UC-14 Report student))
    UC15((UC-15 Reconcile payment))
  end

  Student --- UC1 & UC2 & UC3 & UC4 & UC5 & UC6 & UC7
  Office --- UC1 & UC8 & UC9 & UC10 & UC11 & UC12 & UC15
  Staff --- UC1 & UC13 & UC14
  UC4 -. include .-> UC15
  UC7 -. include .-> UC4
  UC4 --- GW
  UC10 --- GW
  UC11 --- GW
  UC15 --- GW
```

### 6.1 Main use case descriptions

**UC-04 Pay fee**

| | |
|---|---|
| Actor | Student (primary), Mock payment gateway (secondary) |
| Pre-condition | Student is logged in and has a pending registration |
| Main flow | 1. Student opens the payment page. 2. System creates (or reuses) a quote with the fee and late fee, held for 15 min. 3. Student picks card / wallet / Raast and enters details. 4. System validates the details and moves the payment to "processing". 5. System sends the charge to the gateway with the payment reference. 6. Gateway approves. 7. System marks the payment paid, activates the registration and issues the pass (UC-05). |
| Alternative 6a | Gateway declines: payment marked failed with reason; student can try again with a new quote. |
| Alternative 6b | Gateway times out: payment stays "processing"; student is told not to pay again; UC-15 resolves it. |
| Alternative 4a | Student presses Pay again / second tab: the payment is no longer "quoted", so nothing is charged and the status page is shown. |
| Alternative 2a | Quote older than 15 min: it expires and a new quote is made with the current fee. |
| Post-condition | Exactly one charge exists at the gateway for the reference; payment is paid only if the gateway captured it. |

**UC-07 Change route**

| | |
|---|---|
| Actor | Student |
| Pre-condition | Student has an active pass this semester and no pending change |
| Main flow | 1. Student opens Change route and sees the difference for each route. 2. Student picks a route and stop. 3. System computes (new fee - old fee) x days left / total days, rounded to Rs 10. 4a. Difference > 0: a pending registration and a quote are created; student pays (UC-04); on payment the old pass is revoked and a new pass issued. 4b. Difference <= 0: switched at once; old pass revoked, new pass issued; a refund for the difference is queued. |
| Alternative | Same route, other stop: only the stop is updated; same pass. |
| Post-condition | Exactly one active pass; the old pass is rejected by bus staff. |

**UC-13 Check pass**

| | |
|---|---|
| Actor | Bus staff |
| Pre-condition | Logged in, bus selected |
| Main flow | 1. Staff scans the QR or types the code. 2. System checks the signature, finds the pass, and checks status, expiry and route. 3. System shows VALID with the student's name, roll number and stop, and logs the check. |
| Alternative | Any check fails: REJECTED with the reason; staff can report the student (UC-14). |

**UC-15 Reconcile payment**

| | |
|---|---|
| Actor | System (triggered by student status page, office, or `flask reconcile`) |
| Main flow | 1. For a payment in "processing", ask the gateway for the result of its reference. 2. Captured: mark paid and issue the pass. 3. Reversed/declined: mark failed. 4. No record after 2 minutes: mark failed (request never reached the bank). 5. Still pending: leave it. |

## 7. Traceability matrix

| Requirement | Use case | User story | Test cases (D5) |
|---|---|---|---|
| FR-01 | UC-01 | US-01 | TC-21, TC-24 |
| FR-02, FR-25 | UC-01 | US-15 | TC-07, TC-07b/c/d, TC-22b |
| FR-03, FR-04 | UC-02 | US-02 | TC-01, TC-27 |
| FR-05 | UC-03 | US-03 | TC-02, TC-02b |
| FR-06 | UC-04 | US-04 | TC-01, TC-18, TC-19 |
| FR-07 | UC-04 | US-04 | TC-08, TC-08b |
| FR-08 | UC-04, UC-15 | US-05 | TC-03, TC-03b, TC-03c, TC-04, TC-04b, TC-04c, TC-30 |
| FR-09, FR-10 | UC-05 | US-06, US-07 | TC-01, TC-01b |
| FR-11 | UC-06 | US-06 | Manual (screenshot 09) |
| FR-12, FR-13 | UC-07 | US-08 | TC-05, TC-05b-e |
| FR-14 | UC-08 | US-09 | TC-28 |
| FR-15 | UC-09 | US-10 | TC-29, TC-02b |
| FR-16 | UC-10 | US-11 | TC-25 |
| FR-17 | UC-15 | US-11 | TC-30 |
| FR-18 | UC-11 | US-11 | TC-05b, TC-26 |
| FR-19, FR-20 | UC-12 | US-12 | TC-27, TC-09 |
| FR-21, FR-24 | UC-14 | US-14 | TC-31 |
| FR-22, FR-23 | UC-13 | US-13 | TC-06 series |
| FR-26 | all | US-15 | TC-20, TC-22, TC-23 |

## Appendix A - Student questionnaire

1. Roll number (optional) and batch.
2. Do you use the university point bus? (Every day / Some days / Not this semester but before / Never)
3. Which route / area?
4. How long did you spend getting the challan, paying at the bank and getting your transport card last semester? (< 30 min / 30-60 min / 1-2 h / more than 2 h)
5. Have you ever lost a challan or paid receipt? (Yes / No)
6. Have you ever paid a late fee? Did you understand how it was calculated? (Yes, understood / Yes, not sure / No)
7. Which payment method would you use? (Debit/credit card / JazzCash / Easypaisa / Bank app or Raast / Cash only)
8. Have you changed route, or wanted to, in the middle of a semester? What happened?
9. Would you be happy to show a bus pass on your phone instead of a card? (Yes / No / Not sure)
10. What would worry you about paying online? (free text)
11. Anything else the system should do? (free text)

## Appendix B - Transport office interview guide

1. Walk us through what happens from challan to transport card today.
2. How many students register each semester? How many in the first week?
3. How do you check that a stamped challan is genuine?
4. How is the late fee decided? Who can waive it?
5. What happens when a student changes route mid-semester? How is the money settled?
6. How do bus staff check passes today? What happens with students riding without one?
7. Which reports or lists do you prepare each semester and for whom?
8. How are refunds handled today?
9. What would make your work easier in the first two weeks of a semester?
10. Any concerns about moving to online payment?

## Appendix C - Evidence

*Attach here: survey response summary (Google Form charts or exported CSV, at least 10 responses) and the
interview notes, signed or confirmed by the staff member interviewed, with date.*
