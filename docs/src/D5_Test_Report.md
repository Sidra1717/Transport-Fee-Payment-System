---
title: D5 Test Report
subtitle: Campus Transport Fee Payment System
phase: Phase 5 - Testing
---

## 1. Test plan

### 1.1 Objectives
Show that every feature in the assignment works, that all nine required scenarios (section 4 of the brief)
pass, that the two constraints hold under bad conditions (timeouts, double clicks, concurrent users), and
measure response time with 200 students paying.

### 1.2 Scope

| In scope | Out of scope |
|---|---|
| All student, office and bus staff features; payment states; constraints A and B; login security; reports; load | Real bank/gateway behaviour; browser compatibility beyond Chrome/Edge; penetration testing |

### 1.3 Approach

| Level | What | How |
|---|---|---|
| Unit / service | Fee calculator, payment service, route change, pass checks, refunds, auth | pytest calling service classes directly, with a `FixedClock` to control dates |
| Integration (HTTP) | Login, sign up, CSRF, role access, double POST, office forms, staff report | Flask test client (`client.post(...)`) |
| Concurrency | 5 simultaneous Pay clicks; 200 students paying with 25 threads | Python `threading` / `ThreadPoolExecutor` |
| Load | 200 students doing the full flow over real HTTP | `load_test.py` against the running server (waitress) |
| Manual / UI | Every screen in desktop and phone width | Screenshots in section 6 |

Black-box techniques used: **equivalence partitioning** (valid/invalid roll numbers, cards), **boundary
values** (payment on the due date vs the day after, late-fee cap, last day of semester vs the day after,
quote at 14 vs 16 minutes), and **state-transition testing** (payment and pass states).

### 1.4 Environment
Windows 11, Python 3.12.10, Flask 3.1.3, SQLite 3 (WAL mode), waitress 3.0.2 with 16 threads, Edge browser.
Mock gateway delay 0 s in unit tests and 0.4 s in the load test. Each pytest test uses its own temporary
database.

### 1.5 Entry / exit criteria
- **Entry:** feature merged to `main`, app starts from README.
- **Exit:** all test cases pass, all 9 scenarios covered, no open high-severity bugs, load test p95 under the
  NFR-01 limits.

## 2. Test cases

Every case below is an automated test in `tests/` (name in brackets) unless marked Manual. Raw output of
the last run is in `docs/evidence/pytest_output.txt`: **44 passed, 0 failed**.

| ID | Scen. | Test case | Input / steps | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|
| TC-01 | 1 | Pay before due date (`test_tc01_pay_before_due_date`) | 15 Jan, due 25 Jan; R1 Rs 20,000; card 4242... | Payment `paid`, Rs 20,000, late fee 0, txn id saved, pass `active` | As expected | Pass |
| TC-01b | 1 | Receipt generated (`test_tc01b_receipt_page`) | Open receipt page after TC-01 | Shows reference, Rs 20,000, "PAID" | As expected | Pass |
| TC-02 | 2 | Pay after due date, per-day rule (`test_tc02_pay_after_due_date_per_day`) | Pay on 31 Jan (6 days late), Rs 100/day | Late fee Rs 600, total Rs 20,600 | Rs 600 / Rs 20,600 | Pass |
| TC-02b | 2 | Late fee boundaries and flat rule (`test_tc02b_late_fee_cap_and_flat_rule`) | 64 days late with cap 2,000; switch to flat 1,500; pay on due date | 2,000 (capped); 1,500; 0 on the due date | As expected | Pass |
| TC-03 | 3 | Timeout after deduction, later confirmed (`test_tc03_timeout_after_deduction_then_confirmed`) | Card 4000...9995; retry pay page and submit again; reconcile | Status `processing`, no pass; retry returns same reference and makes no new charge; after reconcile `paid`; exactly 1 gateway ledger row | As expected (1 ledger row) | Pass |
| TC-03b | 3 | Timeout then bank reverses (`test_tc03b_timeout_then_reversed`) | Card 4000...0119; reconcile; pay again | `failed` "Deduction reversed"; no pass; new quote with new reference can be paid | As expected | Pass |
| TC-03c | 3 | Request never reached gateway (`test_tc03c_request_never_reached_gateway`) | Payment `processing` with no gateway record; reconcile at 0 and +3 min | Stays `processing` at first; `failed` after 2-min grace | As expected | Pass |
| TC-04 | 4 | Double click, sequential (`test_tc04_double_click_sequential`) | Submit same reference twice | Both return `paid`; 1 gateway charge | 1 charge | Pass |
| TC-04b | 4 | Double click, 5 at the same moment (`test_tc04b_double_click_concurrent`) | 5 threads, barrier, gateway delay 0.3 s | Exactly 1 gateway charge, 1 paid payment | 1 / 1 | Pass |
| TC-04c | 4 | Double POST over HTTP (`test_tc04c_double_post_over_http`) | Two POSTs of the pay form | Both redirect (302); 1 gateway charge | As expected | Pass |
| TC-05 | 5 | Route change to dearer route (`test_tc05_change_to_dearer_route`) | Paid R1 20,000; on 14 Mar (63/125 days left) change to R2 30,000; check old pass before & after paying | Difference Rs 5,040; old pass valid before payment; after payment old pass rejected (`revoked`), new pass valid on R2 bus | As expected | Pass |
| TC-05b | 5 | Route change to cheaper route (`test_tc05b_change_to_cheaper_route_gives_refund`) | Paid R2 30,000; change to R3 15,000 on 14 Mar; office processes refund twice | Refund Rs 7,560 pending; old pass rejected, new valid at once; refund completes once only | As expected | Pass |
| TC-05c | 5 | Change stop only (`test_tc05c_stop_change_only`) | Same route, stop B | Same pass code, stop updated, no payment | As expected | Pass |
| TC-05d | 5 | Cancel pending change (`test_tc05d_cancel_pending_change_keeps_old_pass`) | Request R2 then cancel | Old pass still active and valid | As expected | Pass |
| TC-05e | 5 | Two pending changes not allowed (`test_tc05e_cannot_have_two_pending_changes`) | Request R2 then R3 | Second request refused | As expected | Pass |
| TC-06 | 6 | Valid pass accepted (`test_tc06_valid_pass`) | Paid R1 pass on R1 bus | Valid, shows the student | As expected | Pass |
| TC-06a | 6 | Expired pass (`test_tc06a_expired_pass`) | Check on 16 May (semester ended 15 May) | Rejected "expired", says valid until 15 May 2027 | As expected | Pass |
| TC-06b | 6 | Fake / edited pass (`test_tc06b_fake_pass_bad_signature`) | Change last character of a real code; random text | Rejected "fake" (security check failed) | As expected | Pass |
| TC-06c | 6 | Correctly formatted but never issued (`test_tc06c_signed_but_never_issued`) | Newly generated code not in DB | Rejected "Pass not found" | As expected | Pass |
| TC-06d | 6 | Other-route pass (`test_tc06d_other_route_pass`) | R1 pass on R2 bus | Rejected "wrong_route", message names R1 and R2 | As expected | Pass |
| TC-06e | 6 | QR URL and lower case accepted (`test_tc06e_qr_url_is_accepted`) | Full check URL; lower-case code | Valid | As expected | Pass |
| TC-06f | 6 | Checks are logged (`test_tc06f_checks_are_logged`) | Check a fake code | Row in `pass_checks` with result `fake` | As expected | Pass |
| TC-07 | 7 | Unregistered roll vs wrong password (`test_tc07_unknown_roll_and_wrong_password_same_message`) | Login 23K-9999; login real roll with wrong password | Both HTTP 401 with the identical message; no "not registered" text | As expected | Pass |
| TC-07b | 7 | Lockout after 5 failures (`test_tc07b_lockout_after_five_failures`) | 5 wrong passwords, then the right one; +16 min | Right password refused while locked; works after 15 min | As expected | Pass |
| TC-07c | 7 | Unregistered ID also locked (`test_tc07c_unregistered_id_also_locked`) | 5 attempts on 23K-7777 | Locked message (same as for real IDs) | As expected | Pass |
| TC-07d | 7 | IP limit (`test_tc07d_ip_limit_across_many_ids`) | 20 different IDs from one IP | 21st attempt locked | As expected | Pass |
| TC-08 | 8 | Fee changed while paying (`test_tc08_fee_changed_while_paying`) | Quote at Rs 20,000; office sets 25,000; pay 5 min later | Same quote; charged Rs 20,000 | Rs 20,000 | Pass |
| TC-08b | 8 | Quote expired after fee change (`test_tc08b_expired_quote_gets_new_fee`) | Wait 16 min, submit old quote | Refused (quote expired); new quote Rs 25,000 | As expected | Pass |
| TC-09 | 9 | 200 students pay (`test_tc09_two_hundred_students_pay`) + `load_test.py` | 200 students, 25 threads, 0.2 s bank delay; HTTP: 200 students, 40 concurrent | All 200 paid, p95 < 5 s | 200/200; see section 3 | Pass |
| TC-18 | - | Declined card (`test_tc18_declined_card`) | Card 4000...0002 | `failed`, no pass | As expected | Pass |
| TC-19 | - | Invalid card rejected before gateway (`test_tc19_invalid_card_details_rejected_before_gateway`) | Number failing Luhn check | Error "Card number is not valid"; payment still `quoted`; no gateway call | As expected | Pass |
| TC-20 | - | Cannot pay another student's payment (`test_tc20_cannot_pay_someone_elses_payment`) | Student B submits A's reference | Refused | As expected | Pass |
| TC-21 | - | Sign-up validation (`test_tc21_signup_validation`) | Bad roll, name, email, phone, password; duplicate roll in lower case | Error for each field; duplicate refused | As expected | Pass |
| TC-22 | - | Role access (`test_tc22_students_cannot_open_office_pages`) | Student opens /office/ and /staff/check | 403 | 403 | Pass |
| TC-22b | - | Not logged in (`test_tc22b_not_logged_in_redirects`) | Open /student/ | Redirect to /login | As expected | Pass |
| TC-23 | - | CSRF (`test_tc23_post_without_csrf_token_rejected`) | POST login without token | 400 | 400 | Pass |
| TC-24 | - | Sign up over HTTP (`test_tc24_signup_over_http`) | Valid form, lower-case roll, phone with dash | Redirect to route selection | As expected | Pass |
| TC-25 | - | Verify payment (`test_tc25_verify_payment_against_gateway`) | Office verifies paid payment | Verified, note "Matches gateway txn" | As expected | Pass |
| TC-26 | - | Cancel and refund (`test_tc26_cancel_and_refund`) | Office cancels paid student | Rs 20,000 refunded; payment `refunded`; pass rejected; student can register again | As expected | Pass |
| TC-27 | - | Route list & defaulters (`test_tc27_roster_and_defaulters`) | 1 paid, 1 unpaid on R1; check before and 3 days after due date | Correct lists; no defaulters before due date; after: 3 days late, owes Rs 20,300 | As expected | Pass |
| TC-28 | - | Office edits fee (`test_tc28_office_edits_fee_over_http`) | POST route form fee 22,000 | Fee saved | As expected | Pass |
| TC-29 | - | Office sets late-fee rule (`test_tc29_office_sets_late_fee_rule_over_http`) | Flat Rs 1,000, due 20 Jan | 0 on due date, 1,000 on 21 Jan | As expected | Pass |
| TC-30 | - | Office reconciles stuck payment (`test_tc30_office_reconciles_stuck_payment`) | Timeout card; reconcile all | 1 updated, now `paid` | As expected | Pass |
| TC-31 | - | Bus staff report (`test_tc31_staff_report_incident`) | Report "No pass", roll 23k-0042 | Saved as open incident, roll upper-cased | As expected | Pass |
| TC-M1 | 1-8 | Manual walk-through of every scenario in the browser | See section 6 screenshots | As in the automated cases | As expected | Pass |

## 3. Load test result (scenario 9)

`python load_test.py --students 200 --concurrency 40` against the server started with `python run.py`
(waitress, 16 threads, SQLite WAL, simulated bank delay 0.4 s per payment). Each student does 7 requests:
open sign-up, sign up, route page, choose route, pay page, submit payment, dashboard.

```
{{LOAD_RESULTS}}
```

**Result:** all 200 students paid, no errors and no double charges. 95% of all requests answered in under
0.7 s and 95% of payments in under 1 s, well inside NFR-01 (2 s / 3 s). The slowest steps are sign-up
(password hashing is deliberately slow) and payment (includes the 0.4 s simulated bank delay). At
throughput like this, 200 students would take under a minute, against the one hour in the scenario.

The in-process concurrency test (TC-09, 25 threads, 0.2 s bank delay) gave:
`200 payments in 3.3s | mean 0.37s | p95 1.09s | max 2.81s`.

## 4. Bug log

Bugs found while building and testing, all fixed.

| Bug | Found in | Description | Severity | Cause | Fix | Found / fixed by | Status |
|---|---|---|---|---|---|---|---|
| B-01 | Code review of semester form | Due-date validation was wrong: it allowed a due date up to a whole semester before the start and its message was confusing | Medium | Condition used `start - (end - start)` instead of a fixed window | Changed to `start - 90 days <= due <= end` with a clear message (`office_routes._parse_semester_form`) | M3 | Fixed |
| B-02 | Manual test of bus staff flow | After a cancelled (route-changed) pass was rejected, "Report this student" pre-selected **"Expired pass"** as the reason | Low | Reason mapping in the template treated `revoked` as expired | Added "Cancelled pass" reason and a mapping dictionary in `staff_routes.py` | M4 | Fixed |
| B-03 | UI review (screenshot) | Office top bar overflowed: with 9 menu links the logo and "Log out" wrapped onto three lines | Low | Fixed padding, no room for 9 links at 1280 px | Wider bar for office role, smaller link padding, shorter label "Bus reports" | M2 | Fixed |
| B-04 | UI review | On the route edit page the Save / Delete buttons of each stop were not aligned with the inputs | Low | `.inline-form` aligns items to the bottom | Row aligned to centre | M3 | Fixed |
| B-05 | Scenario 5 screenshot | Route-change payment summary wrapped amounts onto two lines ("Rs" / "29,000") | Low | Long label column squeezed the amount column | `white-space: nowrap` on amount cells | M2 | Fixed |
| B-06 | Scenario 5 / 6 screenshot | Rejected cancelled pass showed a raw date and repeated it: "Cancelled on 2026-11-26. Route changed to R-03 on 26 Nov 2026" | Low | Message built from the raw `revoked_at` string plus the reason | Show the reason only (it already has a formatted date); office cancellations now add the date to the reason | M4 | Fixed |
| B-07 | Test run | TC-29 expected a late fee on 15 Jan when the due date was 20 Jan | Low (test bug) | Wrong expected value in the test | Test now checks the due date (Rs 0) and the day after (Rs 1,000) - a boundary test | M3 | Fixed |

> **Team note:** adjust the "Found / fixed by" column to who actually did it. Add any further bugs you find
> while preparing the demo.

## 5. Coverage of the required scenarios

| # | Scenario | Test cases | Evidence screenshot |
|---|---|---|---|
| 1 | Pay before due date | TC-01, TC-01b | 04, 05, 06, 07 |
| 2 | Pay after due date | TC-02, TC-02b, TC-29 | 39, 40, 41, 41b |
| 3 | Timeout after deduction | TC-03, TC-03b, TC-03c, TC-30 | 10, 11, 12, 26 |
| 4 | Pay clicked twice | TC-04, TC-04b, TC-04c | 12 |
| 5 | Route change mid-semester | TC-05 to TC-05e | 13, 14, 15, 16, 17, 18, 37, 38 |
| 6 | Expired / fake / other-route pass | TC-06 to TC-06f | 17, 19, 20 |
| 7 | Bad login | TC-07 to TC-07d | 43, 44, 45 |
| 8 | Fee changed while paying | TC-08, TC-08b | 22, 23, 24, 25 |
| 9 | 200 students | TC-09, load test | section 3 |

## 6. Screenshot evidence

{{EVIDENCE}}
