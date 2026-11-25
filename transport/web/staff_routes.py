from flask import (Blueprint, flash, redirect, render_template, request, session,
                   url_for)

from .helpers import current_user, get_services, int_or_none, login_required

bp = Blueprint("staff", __name__, url_prefix="/staff")

REPORT_REASONS = ["No pass", "Expired pass", "Cancelled pass", "Pass for another route",
                  "Fake / edited pass", "Refused to show pass", "Other"]

# what to pre-select in the report form after a failed check
RESULT_TO_REASON = {"fake": "Fake / edited pass", "expired": "Expired pass",
                    "revoked": "Cancelled pass", "wrong_route": "Pass for another route"}


def _current_bus(repos):
    bus_id = session.get("bus_id")
    return repos.routes.get_bus(bus_id) if bus_id else None


@bp.route("/check", methods=["GET", "POST"])
@login_required("bus_staff", "office")
def check():
    svc = get_services()
    repos, user = svc.repos, current_user()
    buses = repos.routes.buses()
    routes = {r.id: r for r in repos.routes.all()}

    if request.method == "POST" and "bus_id" in request.form:
        bus = repos.routes.get_bus(int_or_none(request.form.get("bus_id")))
        if bus:
            session["bus_id"] = bus.id
        return redirect(url_for("staff.check"))

    bus = _current_bus(repos)
    result = None
    code = request.values.get("code", "").strip()
    if code:
        if bus is None:
            flash("Select which bus you are on first.", "error")
        else:
            result = svc.passes.check(code, bus, user)

    return render_template("staff/check.html", buses=buses, routes=routes, bus=bus, code=code,
                           result=result, reasons=RESULT_TO_REASON,
                           recent=repos.pass_checks.recent_for_staff(user.id))


@bp.route("/report", methods=["GET", "POST"])
@login_required("bus_staff", "office")
def report():
    svc = get_services()
    repos = svc.repos
    bus = _current_bus(repos)
    if request.method == "POST":
        reason = request.form.get("reason")
        bus_id = int_or_none(request.form.get("bus_id"))
        roll_no = request.form.get("roll_no", "").strip().upper()
        if reason not in REPORT_REASONS or not repos.routes.get_bus(bus_id):
            flash("Pick the bus and a reason.", "error")
        elif not roll_no and not request.form.get("description", "").strip():
            flash("Give the roll number, or describe the student if they wouldn't say.", "error")
        else:
            notes = request.form.get("description", "").strip()
            repos.incidents.create(current_user().id, bus_id, roll_no or None,
                                   request.form.get("pass_code", "").strip().upper() or None,
                                   reason, notes, svc.clock.now())
            flash("Report sent to the transport office.", "success")
            return redirect(url_for("staff.check"))

    return render_template("staff/report.html", buses=repos.routes.buses(), bus=bus,
                           reasons=REPORT_REASONS,
                           prefill={"roll_no": request.args.get("roll_no", ""),
                                    "pass_code": request.args.get("code", ""),
                                    "reason": request.args.get("reason", "")})
