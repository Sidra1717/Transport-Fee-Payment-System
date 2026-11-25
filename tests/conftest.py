import re
import sys
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from transport import create_app                                   # noqa: E402
from transport.clock import FixedClock                             # noqa: E402
from transport.config import TestConfig                            # noqa: E402
from transport.services import Services                            # noqa: E402
from transport.services.payment_gateway import CardPayment         # noqa: E402

GOOD_CARD = "4242424242424242"
DECLINE_CARD = "4000000000000002"
TIMEOUT_CAPTURED_CARD = "4000000000009995"
TIMEOUT_REVERSED_CARD = "4000000000000119"

SEMESTER_START = date(2027, 1, 11)
SEMESTER_END = date(2027, 5, 15)
DUE_DATE = date(2027, 1, 25)


def card(number=GOOD_CARD):
    return CardPayment(number, "12/30", "123", "Test Student")


@pytest.fixture
def clock():
    return FixedClock(datetime(2027, 1, 15, 9, 0, 0))


@pytest.fixture
def app(tmp_path, clock):
    app = create_app(TestConfig, clock=clock, DATABASE=str(tmp_path / "test.db"))
    with closing(app.extensions["db"].connect()) as conn:
        svc = Services(conn, clock, app.extensions["gateway"], app.config)
        build_base_data(svc)
    return app


@pytest.fixture
def svc(app, clock):
    conn = app.extensions["db"].connect()
    yield Services(conn, clock, app.extensions["gateway"], app.config)
    conn.close()


@pytest.fixture
def client(app):
    return app.test_client()


def build_base_data(svc):
    repos, now = svc.repos, svc.clock.now()
    sem = repos.semesters.create("Spring 2027", SEMESTER_START, SEMESTER_END, DUE_DATE,
                                 "per_day", 100, 2000)
    repos.semesters.make_current(sem.id)
    for code, name, fee in (("R1", "Gulshan", 20000), ("R2", "Defence", 30000), ("R3", "Malir", 15000)):
        route = repos.routes.create(code, name, fee, now)
        repos.routes.add_stop(route.id, f"{name} Stop A", "07:00", 1)
        repos.routes.add_stop(route.id, f"{name} Stop B", "07:10", 2)
        repos.routes.add_bus(f"BUS-{code}", route.id, 50)
    svc.auth.create_staff("TO-01", "Office", "office", "Staff@123")
    svc.auth.create_staff("BS-01", "Driver", "bus_staff", "Staff@123")


# ---------------------------------------------------------------- helpers
def semester(svc):
    return svc.repos.semesters.current()


def route(svc, code):
    return next(r for r in svc.repos.routes.all() if r.code == code)


def first_stop(svc, code):
    return svc.repos.routes.stops(route(svc, code).id)[0]


def bus(svc, code):
    return svc.repos.routes.buses(route(svc, code).id)[0]


def new_student(svc, roll="23K-0001", password="Secret123"):
    return svc.auth.register_student(roll, "Test Student", "t@nu.edu.pk", "03001234567",
                                     password, password)


def register(svc, student, code="R1"):
    return svc.enrollment.choose_route(student, semester(svc), route(svc, code).id,
                                       first_stop(svc, code).id)


def pay(svc, student, code="R1", number=GOOD_CARD):
    reg = register(svc, student, code)
    quote = svc.payments.quote_for(reg)
    return svc.payments.submit(quote.reference, student.id, card(number))


def active_pass(svc, student):
    reg = svc.repos.registrations.active_for(student.id, semester(svc).id)
    return svc.repos.passes.for_registration(reg.id) if reg else None


def staff(svc):
    return svc.repos.users.by_login_id("BS-01")


def csrf(html):
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def web_login(client, login_id, password):
    token = csrf(client.get("/login").get_data(as_text=True))
    return client.post("/login", data={"csrf_token": token, "login_id": login_id,
                                       "password": password})
