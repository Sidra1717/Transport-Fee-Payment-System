"""Scenario 7 (login) plus sign-up validation and access control."""
import pytest

from transport.services.auth_service import AuthError, LoginLocked, SignupError

from conftest import csrf, new_student, web_login


def test_tc07_unknown_roll_and_wrong_password_same_message(client, svc):
    new_student(svc, "23K-0001", "Secret123")
    r1 = web_login(client, "23K-9999", "whatever1")
    r2 = web_login(client, "23K-0001", "wrongpass1")
    t1, t2 = r1.get_data(as_text=True), r2.get_data(as_text=True)
    assert r1.status_code == r2.status_code == 401
    msg = "Roll number / staff ID or password is incorrect."
    assert msg in t1 and msg in t2
    assert "not registered" not in t1.lower() and "no such" not in t1.lower()


def test_tc07b_lockout_after_five_failures(svc, clock):
    new_student(svc, "23K-0001", "Secret123")
    for _ in range(5):
        with pytest.raises(AuthError):
            svc.auth.login("23K-0001", "wrong", ip="1.1.1.1")
    # even the right password is refused while locked
    with pytest.raises(LoginLocked):
        svc.auth.login("23K-0001", "Secret123", ip="1.1.1.1")
    clock.advance(minutes=16)
    assert svc.auth.login("23K-0001", "Secret123", ip="1.1.1.1").login_id == "23K-0001"


def test_tc07c_unregistered_id_also_locked(svc):
    """Locking applies to unknown ids too, so the lock message can't be used to find real accounts."""
    for _ in range(5):
        with pytest.raises(AuthError):
            svc.auth.login("23K-7777", "guess", ip="2.2.2.2")
    with pytest.raises(LoginLocked):
        svc.auth.login("23K-7777", "guess", ip="2.2.2.2")


def test_tc07d_ip_limit_across_many_ids(svc):
    for i in range(20):
        with pytest.raises(AuthError):
            svc.auth.login(f"23K-{i:04d}", "guess", ip="3.3.3.3")
    with pytest.raises(LoginLocked):
        svc.auth.login("23K-5555", "guess", ip="3.3.3.3")


def test_tc21_signup_validation(svc):
    with pytest.raises(SignupError) as err:
        svc.auth.register_student("230412", "A", "bad", "123", "short", "short")
    assert set(err.value.errors) >= {"roll_no", "full_name", "email", "phone", "password"}
    new_student(svc, "23K-0001")
    with pytest.raises(SignupError) as err:
        new_student(svc, "23k-0001")                             # same roll, lower case
    assert "already registered" in err.value.errors["roll_no"]


def test_tc22_students_cannot_open_office_pages(client, svc):
    new_student(svc, "23K-0001", "Secret123")
    web_login(client, "23K-0001", "Secret123")
    assert client.get("/office/").status_code == 403
    assert client.get("/staff/check").status_code == 403


def test_tc22b_not_logged_in_redirects(client):
    r = client.get("/student/")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_tc23_post_without_csrf_token_rejected(client, svc):
    new_student(svc, "23K-0001", "Secret123")
    r = client.post("/login", data={"login_id": "23K-0001", "password": "Secret123"})
    assert r.status_code == 400


def test_tc24_signup_over_http(client):
    token = csrf(client.get("/register").get_data(as_text=True))
    r = client.post("/register", data={"csrf_token": token, "roll_no": "24k-0101",
                                       "full_name": "Sara Ahmed", "email": "k240101@nu.edu.pk",
                                       "phone": "0300-1234567", "password": "Pakistan1",
                                       "confirm": "Pakistan1"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/student/route")
