from flask import (Blueprint, flash, redirect, render_template, request, session,
                   url_for)

from ..services.auth_service import AuthError, SignupError
from .helpers import current_user, get_services

bp = Blueprint("auth", __name__)


def _safe_next(target):
    # only allow redirects inside this site
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return None


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user() and request.method == "GET":
        return redirect(url_for(current_user().home_endpoint))

    login_id = ""
    if request.method == "POST":
        login_id = request.form.get("login_id", "")
        try:
            user = get_services().auth.login(login_id, request.form.get("password", ""),
                                             ip=request.remote_addr or "unknown")
        except AuthError as exc:
            flash(str(exc), "error")
            return render_template("auth/login.html", login_id=login_id), 401

        session.clear()
        session["user_id"] = user.id
        return redirect(_safe_next(request.args.get("next")) or url_for(user.home_endpoint))

    return render_template("auth/login.html", login_id=login_id)


@bp.route("/register", methods=["GET", "POST"])
def register():
    form, errors = {}, {}
    if request.method == "POST":
        form = request.form
        try:
            student = get_services().auth.register_student(
                form.get("roll_no"), form.get("full_name"), form.get("email"), form.get("phone"),
                form.get("password"), form.get("confirm"))
        except SignupError as exc:
            errors = exc.errors
        else:
            session.clear()
            session["user_id"] = student.id
            flash("Account created. Pick your route to get started.", "success")
            return redirect(url_for("student.choose_route"))
    return render_template("auth/register.html", form=form, errors=errors)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
