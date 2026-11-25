"""Scenario 9: 200 students paying at the start of the semester.

This in-process version runs 200 full payments (with a simulated 0.2 s
bank delay each) through 25 worker threads and checks every one is paid
exactly once. For the HTTP-level measurement used in the test report,
run load_test.py against a running server.
"""
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

from transport.services import Services
from transport.services.payment_gateway import MockPaymentGateway

from conftest import card, first_stop, route, semester

STUDENTS = 200


def test_tc09_two_hundred_students_pay(app, svc, clock):
    gateway = MockPaymentGateway(app.extensions["db"], clock, delay=0.2)
    codes = ["R1", "R2", "R3"]
    students = []
    for i in range(STUDENTS):
        students.append(svc.repos.users.create(f"26K-{i:04d}", f"Load {i}", "x@nu.edu.pk",
                                               "03000000000", "x", "student", clock.now()))
    timings = []

    def one(i):
        student = students[i]
        code = codes[i % 3]
        with closing(app.extensions["db"].connect()) as conn:
            s = Services(conn, clock, gateway, app.config)
            started = time.perf_counter()
            reg = s.enrollment.choose_route(student, semester(s), route(s, code).id,
                                            first_stop(s, code).id)
            quote = s.payments.quote_for(reg)
            result = s.payments.submit(quote.reference, student.id, card())
            timings.append(time.perf_counter() - started)
            return result.status

    began = time.perf_counter()
    with ThreadPoolExecutor(max_workers=25) as pool:
        statuses = list(pool.map(one, range(STUDENTS)))
    total = time.perf_counter() - began

    assert statuses.count("paid") == STUDENTS
    paid = svc.reports.summary(semester(svc).id)["students_paid"]
    assert paid == STUDENTS

    timings.sort()
    p95 = timings[int(len(timings) * 0.95) - 1]
    print(f"\n200 payments in {total:.1f}s | mean {statistics.mean(timings):.2f}s "
          f"| p95 {p95:.2f}s | max {timings[-1]:.2f}s")
    assert p95 < 5.0, "95% of payments should finish within 5 seconds"
