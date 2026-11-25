import csv
import io
import secrets
from datetime import date, datetime
from functools import wraps

from flask import (Response, abort, current_app, g, redirect, request, session,
                   url_for)

from ..services import Services


# ---------------------------------------------------------------- per request
def get_services() -> Services:
    if "services" not in g:
        conn = current_app.extensions["db"].connect()
        g.conn = conn
        g.services = Services(conn, current_app.extensions["clock"],
                              current_app.extensions["gateway"], current_app.config)
    return g.services


def close_connection(_exc=None):
    conn = g.pop("conn", None)
    if conn is not None:
        conn.close()


def current_user():
    if "user" not in g:
        user_id = session.get("user_id")
        g.user = get_services().repos.users.get(user_id) if user_id else None
        if g.user is not None and not g.user.is_active:
            g.user = None
    return g.user


def login_required(*roles):
    """@login_required("office") - only logged-in users with one of these roles."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = current_user()
            if user is None:
                return redirect(url_for("auth.login", next=request.path))
            if roles and not user.has_role(*roles):
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return decorator


# ---------------------------------------------------------------- CSRF
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(24)
    return session["csrf"]


def check_csrf():
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        if not sent or not secrets.compare_digest(sent, session.get("csrf", "")):
            abort(400)


# ---------------------------------------------------------------- templates
def template_globals():
    return {"current_user": current_user(), "csrf_token": csrf_token,
            "today": current_app.extensions["clock"].today()}


def money(value):
    if value is None:
        return "-"
    sign = "-" if value < 0 else ""
    return f"{sign}Rs {abs(int(value)):,}"


def _parse(value):
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return value
    return value


def nice_date(value):
    value = _parse(value)
    if isinstance(value, (date, datetime)):
        return value.strftime("%d %b %Y")
    return value or "-"


def nice_datetime(value):
    value = _parse(value)
    if isinstance(value, datetime):
        return value.strftime("%d %b %Y, %I:%M %p")
    return nice_date(value)


def csv_response(filename, header, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return Response(buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


def int_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
