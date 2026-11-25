"""Demo data so the system can be shown straight after install.

Everything here goes through the normal services (sign up, choose route,
pay with a sandbox card), so the data is exactly what real use would produce.
Routes/fees can all be edited from the office screens afterwards.
"""
import random
from contextlib import closing
from datetime import timedelta

from .services import Services
from .services.payment_gateway import CardPayment, MockPaymentGateway

ROUTES = [
    ("R-01", "Gulshan-e-Iqbal", 27000, [
        ("Nipa Chowrangi", "06:45"), ("Civic Centre", "06:52"), ("Gulshan Chowrangi", "07:00"),
        ("Disco Bakery", "07:05"), ("Safoora Chowrangi", "07:20")]),
    ("R-02", "North Nazimabad", 29000, [
        ("Hyderi Market", "06:35"), ("Five Star Chowrangi", "06:42"), ("Nagan Chowrangi", "06:50"),
        ("Sohrab Goth", "07:05")]),
    ("R-03", "Defence / Clifton", 34000, [
        ("Teen Talwar", "06:20"), ("Khayaban-e-Ittehad", "06:30"), ("Baloch Colony", "06:45"),
        ("Shah Faisal Colony", "07:00"), ("Malir Halt", "07:15")]),
    ("R-04", "Gulistan-e-Jauhar", 24000, [
        ("Johar Mor", "06:55"), ("Kamran Chowrangi", "07:02"), ("Perfume Chowk", "07:08"),
        ("Rabia City", "07:15")]),
    ("R-05", "Saddar / Tariq Road", 31000, [
        ("Empress Market", "06:25"), ("Tariq Road", "06:40"), ("Shahrah-e-Faisal (FTC)", "06:48"),
        ("Drigh Road", "07:00")]),
    ("R-06", "Malir / Model Colony", 21000, [
        ("Model Colony", "07:00"), ("Malir 15", "07:08"), ("Quaidabad", "07:20")]),
]

BUSES = [("KB-1101", "R-01"), ("KB-1102", "R-01"), ("KB-1201", "R-02"), ("KB-1301", "R-03"),
         ("KB-1401", "R-04"), ("KB-1501", "R-05"), ("KB-1601", "R-06")]

STUDENTS = [
    "Ayesha Khan", "Hamza Siddiqui", "Fatima Noor", "Usman Tariq", "Zainab Ali", "Bilal Ahmed",
    "Maryam Iqbal", "Saad Qureshi", "Hira Shaikh", "Ali Raza", "Mahnoor Javed", "Taha Hussain",
    "Areeba Malik", "Daniyal Farooq", "Iqra Baig", "Hassan Mirza", "Sana Rehman", "Owais Memon",
    "Rida Zafar", "Talha Ansari", "Noor Fatima", "Umer Sheikh", "Laiba Aslam", "Fahad Chaudhry",
]

STUDENT_PASSWORD = "Student@123"
STAFF_PASSWORD = "Staff@123"


def season_name(day):
    if day.month <= 5:
        return f"Spring {day.year}"
    if day.month <= 7:
        return f"Summer {day.year}"
    return f"Fall {day.year}"


def seed_demo_data(app):
    clock = app.extensions["clock"]
    gateway = MockPaymentGateway(app.extensions["db"], clock, delay=0, settle_seconds=0)
    rng = random.Random(42)

    with closing(app.extensions["db"].connect()) as conn:
        svc = Services(conn, clock, gateway, app.config)
        repos = svc.repos
        today = clock.today()

        start = today - timedelta(days=14)
        semester = repos.semesters.create(season_name(start), start, start + timedelta(days=125),
                                          today + timedelta(days=10), "per_day", 100, 2000)
        repos.semesters.make_current(semester.id)
        semester = repos.semesters.current()

        route_ids = {}
        for code, name, fee, stops in ROUTES:
            route = repos.routes.create(code, name, fee, clock.now())
            route_ids[code] = route.id
            for pos, (stop, time) in enumerate(stops, start=1):
                repos.routes.add_stop(route.id, stop, time, pos)
        for bus_no, code in BUSES:
            repos.routes.add_bus(bus_no, route_ids[code], 50)

        svc.auth.create_staff("TO-01", "Transport Office (Admin)", "office", STAFF_PASSWORD)
        svc.auth.create_staff("BS-01", "Muhammad Aslam", "bus_staff", STAFF_PASSWORD)
        svc.auth.create_staff("BS-02", "Abdul Ghaffar", "bus_staff", STAFF_PASSWORD)

        card = CardPayment("4242424242424242", "12/30", "123", "Demo")
        codes = list(route_ids.keys())
        for i, name in enumerate(STUDENTS):
            roll = f"2{3 + i % 3}K-{(412 + i * 37) % 10000:04d}"
            student = svc.auth.register_student(roll, name, f"k{roll[:2]}{roll[-4:]}@nu.edu.pk",
                                                f"0300{rng.randint(1000000, 9999999)}",
                                                STUDENT_PASSWORD, STUDENT_PASSWORD)
            if i >= 21:
                continue                    # a few students who haven't picked a route yet
            code = codes[i % len(codes)]
            stops = repos.routes.stops(route_ids[code])
            reg = svc.enrollment.choose_route(student, semester, route_ids[code],
                                              rng.choice(stops).id)
            if i % 4 == 3:
                continue                    # registered but not paid
            payment = svc.payments.quote_for(reg)
            svc.payments.submit(payment.reference, student.id, card)

        # a couple of pass checks + one incident so the office screens aren't empty
        staff = repos.users.by_login_id("BS-01")
        bus = repos.routes.buses(route_ids["R-01"])[0]
        repos.incidents.create(staff.id, bus.id, "23K-0523", None, "No pass",
                               "Registered but hasn't paid. Said they would pay this week.", clock.now())
