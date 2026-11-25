"""HTTP load test for scenario 9: 200 students pay in the first hour.

Start the server first (python run.py), then in another terminal:

    python load_test.py                       # 200 students, 40 at a time
    python load_test.py --students 200 --concurrency 50 --url http://127.0.0.1:5000

Each simulated student does the full flow a real one would:
sign up -> choose route -> open pay page -> pay with sandbox card -> open status page.
Response times for every request are recorded and summarised at the end,
and written to load_test_results.txt.
"""
import argparse
import random
import re
import statistics
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import requests

CSRF = re.compile(r'name="csrf_token" value="([^"]+)"')
ROUTE = re.compile(r'name="route_id" value="(\d+)"')
STOP = re.compile(r'name="stop_id" value="(\d+)"')
PAY_FORM = re.compile(r'action="(/student/pay/[^"]+)"')

timings = defaultdict(list)
errors = []


def timed(step, func, *args, **kwargs):
    start = time.perf_counter()
    response = func(*args, **kwargs)
    timings[step].append(time.perf_counter() - start)
    if response.status_code >= 400:
        raise RuntimeError(f"{step}: HTTP {response.status_code}")
    return response


def one_student(base, n, run_id):
    s = requests.Session()
    roll = f"{run_id}K-{n:04d}"
    try:
        page = timed("open sign-up", s.get, f"{base}/register").text
        timed("sign up", s.post, f"{base}/register", data={
            "csrf_token": CSRF.search(page).group(1), "roll_no": roll, "full_name": f"Load Test {n}",
            "email": f"load{n}@nu.edu.pk", "phone": "03001234567",
            "password": "LoadTest123", "confirm": "LoadTest123"})

        page = timed("route page", s.get, f"{base}/student/route").text
        routes = ROUTE.findall(page)
        route_id = random.choice(routes)
        # stops belong to routes in page order; just pick the first stop after the chosen route
        after = page[page.index(f'name="route_id" value="{route_id}"'):]
        stop_id = STOP.search(after).group(1)
        timed("choose route", s.post, f"{base}/student/route", data={
            "csrf_token": CSRF.search(page).group(1), "route_id": route_id, "stop_id": stop_id})

        page = timed("pay page", s.get, f"{base}/student/pay").text
        action = PAY_FORM.search(page).group(1)
        r = timed("submit payment", s.post, f"{base}{action}", data={
            "csrf_token": CSRF.search(page).group(1), "method": "card",
            "card_number": "4242 4242 4242 4242", "expiry": "12/30", "cvv": "123",
            "holder": f"Load Test {n}"})
        if "Payment received" not in r.text:
            raise RuntimeError("payment not confirmed")
        timed("dashboard", s.get, f"{base}/student/")
        return True
    except Exception as exc:      # keep going, but count it
        errors.append(f"{roll}: {exc}")
        return False


def pct(values, p):
    ordered = sorted(values)
    return ordered[max(0, int(round(p / 100 * len(ordered))) - 1)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:5000")
    ap.add_argument("--students", type=int, default=200)
    ap.add_argument("--concurrency", type=int, default=40)
    args = ap.parse_args()
    run_id = random.randint(70, 99)        # roll prefix so repeated runs don't clash

    print(f"Simulating {args.students} students ({args.concurrency} at once) against {args.url} ...")
    began = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        ok = sum(pool.map(lambda n: one_student(args.url, n, run_id), range(1, args.students + 1)))
    total = time.perf_counter() - began

    all_times = [t for v in timings.values() for t in v]
    lines = [
        f"Load test - {time.strftime('%Y-%m-%d %H:%M')}",
        f"Students: {args.students}, concurrent: {args.concurrency}, server: {args.url}",
        f"Completed payments: {ok}/{args.students}   errors: {len(errors)}",
        f"Total time: {total:.1f} s   throughput: {sum(len(v) for v in timings.values()) / total:.1f} requests/s",
        "",
        f"{'Step':<16}{'count':>7}{'mean':>9}{'median':>9}{'p95':>9}{'max':>9}   (seconds)",
    ]
    for step, values in timings.items():
        lines.append(f"{step:<16}{len(values):>7}{statistics.mean(values):>9.3f}"
                     f"{statistics.median(values):>9.3f}{pct(values, 95):>9.3f}{max(values):>9.3f}")
    lines.append(f"{'ALL REQUESTS':<16}{len(all_times):>7}{statistics.mean(all_times):>9.3f}"
                 f"{statistics.median(all_times):>9.3f}{pct(all_times, 95):>9.3f}{max(all_times):>9.3f}")
    if errors:
        lines += ["", "First errors:"] + errors[:10]

    report = "\n".join(lines)
    print("\n" + report)
    with open("load_test_results.txt", "w", encoding="utf-8") as f:
        f.write(report + "\n")


if __name__ == "__main__":
    main()
