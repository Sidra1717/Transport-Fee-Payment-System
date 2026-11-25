import sqlite3
from datetime import date, timedelta

from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   url_for)

from ..database import transaction
from ..services.payment_service import PaymentError
from ..services.refund_service import RefundError
from .helpers import (csv_response, current_user, get_services, int_or_none,
                      login_required)

bp = Blueprint("office", __name__, url_prefix="/office")


@bp.before_request
@login_required("office")
def only_office():
    return None


def _semester_or_404():
    semester = get_services().repos.semesters.current()
    if semester is None:
        flash("No current semester. Set one up first.", "error")
    return semester


# ------------------------------------------------------------------ dashboard
@bp.route("/")
def dashboard():
    svc = get_services()
    semester = svc.repos.semesters.current()
    if semester is None:
        return redirect(url_for("office.semester"))
    return render_template("office/dashboard.html", semester=semester,
                           summary=svc.reports.summary(semester.id),
                           by_route=svc.reports.collection_by_route(semester.id),
                           incidents=svc.repos.incidents.listing(status="open", limit=5),
                           late_fee_today=svc.fees.late_fee(semester, svc.clock.today()))


# ------------------------------------------------------------------ routes
def _route_form(form):
    errors = []
    code = form.get("code", "").strip().upper()
    name = " ".join(form.get("name", "").split())
    fee = int_or_none(form.get("fee"))
    if not code:
        errors.append("Route code is required.")
    if not name:
        errors.append("Route name is required.")
    if fee is None or fee < 0 or fee > 500000:
        errors.append("Fee must be a whole number of rupees.")
    return code, name, fee, errors


@bp.route("/routes")
def routes():
    svc = get_services()
    semester = svc.repos.semesters.current()
    stats = {r["id"]: r for r in svc.reports.collection_by_route(semester.id)} if semester else {}
    items = [(r, len(svc.repos.routes.stops(r.id)), svc.repos.routes.buses(r.id), stats.get(r.id))
             for r in svc.repos.routes.all()]
    return render_template("office/routes.html", items=items)


@bp.route("/routes/new", methods=["GET", "POST"])
def new_route():
    svc = get_services()
    if request.method == "POST":
        code, name, fee, errors = _route_form(request.form)
        if not errors:
            try:
                route = svc.repos.routes.create(code, name, fee, svc.clock.now())
            except sqlite3.IntegrityError:
                errors.append(f"Route code {code} already exists.")
            else:
                flash(f"Route {code} added. Now add its stops.", "success")
                return redirect(url_for("office.edit_route", route_id=route.id))
        for e in errors:
            flash(e, "error")
    return render_template("office/route_form.html", route=None, form=request.form)


@bp.route("/routes/<int:route_id>", methods=["GET", "POST"])
def edit_route(route_id):
    svc = get_services()
    repos = svc.repos
    route = repos.routes.get(route_id) or abort(404)
    if request.method == "POST":
        code, name, fee, errors = _route_form(request.form)
        if not errors:
            try:
                repos.routes.update(route.id, code, name, fee, request.form.get("is_active") == "1",
                                    svc.clock.now())
            except sqlite3.IntegrityError:
                errors.append(f"Route code {code} already exists.")
            else:
                msg = "Route saved."
                if fee != route.fee:
                    msg += (f" New fee Rs {fee:,} applies to new payments. Students already on the"
                            " payment page keep their quoted amount until it expires.")
                flash(msg, "success")
                return redirect(url_for("office.edit_route", route_id=route.id))
        for e in errors:
            flash(e, "error")
    return render_template("office/route_form.html", route=route, form=request.form,
                           stops=repos.routes.stops(route.id), buses=repos.routes.buses(route.id))


@bp.route("/routes/<int:route_id>/stops", methods=["POST"])
def add_stop(route_id):
    repos = get_services().repos
    route = repos.routes.get(route_id) or abort(404)
    name = " ".join(request.form.get("name", "").split())
    if not name:
        flash("Stop name is required.", "error")
    else:
        position = len(repos.routes.stops(route.id)) + 1
        repos.routes.add_stop(route.id, name, request.form.get("pickup_time") or None, position)
        flash(f"Stop '{name}' added.", "success")
    return redirect(url_for("office.edit_route", route_id=route.id) + "#stops")


@bp.route("/stops/<int:stop_id>", methods=["POST"])
def update_stop(stop_id):
    repos = get_services().repos
    stop = repos.routes.get_stop(stop_id) or abort(404)
    if request.form.get("action") == "delete":
        if repos.routes.stop_in_use(stop.id):
            flash("Students are registered at this stop, so it can't be deleted. Rename it instead.",
                  "error")
        else:
            repos.routes.delete_stop(stop.id)
            flash("Stop removed.", "success")
    else:
        name = " ".join(request.form.get("name", "").split()) or stop.name
        position = int_or_none(request.form.get("position")) or stop.position
        repos.routes.update_stop(stop.id, name, request.form.get("pickup_time") or None, position)
        flash("Stop updated.", "success")
    return redirect(url_for("office.edit_route", route_id=stop.route_id) + "#stops")


@bp.route("/routes/<int:route_id>/buses", methods=["POST"])
def add_bus(route_id):
    repos = get_services().repos
    route = repos.routes.get(route_id) or abort(404)
    bus_no = request.form.get("bus_no", "").strip().upper()
    capacity = int_or_none(request.form.get("capacity")) or 50
    if not bus_no:
        flash("Bus number is required.", "error")
    else:
        try:
            repos.routes.add_bus(bus_no, route.id, capacity)
            flash(f"Bus {bus_no} added to {route.code}.", "success")
        except sqlite3.IntegrityError:
            flash(f"Bus {bus_no} is already listed.", "error")
    return redirect(url_for("office.edit_route", route_id=route.id) + "#buses")


@bp.route("/buses/<int:bus_id>/delete", methods=["POST"])
def delete_bus(bus_id):
    repos = get_services().repos
    bus = repos.routes.get_bus(bus_id) or abort(404)
    try:
        repos.routes.delete_bus(bus.id)
        flash(f"Bus {bus.bus_no} removed.", "success")
    except sqlite3.IntegrityError:
        flash("This bus has pass checks recorded against it, so it is kept for the records.", "error")
    return redirect(url_for("office.edit_route", route_id=bus.route_id) + "#buses")


# ------------------------------------------------------------------ semester
def _parse_semester_form(form):
    errors = []
    try:
        start = date.fromisoformat(form.get("start_date", ""))
        end = date.fromisoformat(form.get("end_date", ""))
        due = date.fromisoformat(form.get("due_date", ""))
    except ValueError:
        return None, ["Please fill in all three dates."]
    name = form.get("name", "").strip()
    fee_type = form.get("late_fee_type")
    amount = int_or_none(form.get("late_fee_amount")) or 0
    cap = int_or_none(form.get("late_fee_cap")) or 0
    if not name:
        errors.append("Semester name is required.")
    if end <= start:
        errors.append("End date must be after the start date.")
    if not start - timedelta(days=90) <= due <= end:
        errors.append("Due date must be before the semester ends (and not months before it starts).")
    if fee_type not in ("none", "flat", "per_day"):
        errors.append("Pick a late fee rule.")
    if amount < 0 or cap < 0:
        errors.append("Late fee amounts can't be negative.")
    if fee_type == "none":
        amount, cap = 0, 0
    return (name, start, end, due, fee_type, amount, cap), errors


@bp.route("/semester", methods=["GET", "POST"])
def semester():
    svc = get_services()
    repos = svc.repos
    current = repos.semesters.current()
    if request.method == "POST":
        values, errors = _parse_semester_form(request.form)
        if not errors:
            try:
                with transaction(repos.conn):
                    if request.form.get("mode") == "new" or current is None:
                        created = repos.semesters.create(*values)
                        repos.semesters.make_current(created.id)
                        flash(f"{created.name} created and set as the current semester.", "success")
                    else:
                        repos.semesters.update(current.id, *values)
                        flash("Semester settings saved.", "success")
            except sqlite3.IntegrityError:
                errors.append("A semester with that name already exists.")
            else:
                return redirect(url_for("office.semester"))
        for e in errors:
            flash(e, "error")
    return render_template("office/semester.html", semester=current,
                           all_semesters=repos.semesters.all(),
                           example_fee=svc.fees.late_fee(current, svc.clock.today()) if current else 0)


# ------------------------------------------------------------------ payments
@bp.route("/payments")
def payments():
    svc = get_services()
    status = request.args.get("status", "")
    text = request.args.get("q", "").strip()
    route_id = int_or_none(request.args.get("route"))
    rows = svc.repos.payments.search(status, text, route_id)
    return render_template("office/payments.html", rows=rows, status=status, q=text,
                           route_id=route_id, routes=svc.repos.routes.all())


@bp.route("/payments/<int:payment_id>/verify", methods=["POST"])
def verify_payment(payment_id):
    try:
        ok = get_services().payments.verify(payment_id, current_user())
    except PaymentError as exc:
        flash(str(exc), "error")
    else:
        flash("Payment verified against the gateway record." if ok
              else "Payment does NOT match the gateway record. See the note.", "success" if ok else "error")
    return redirect(request.referrer or url_for("office.payments"))


@bp.route("/payments/<int:payment_id>/check", methods=["POST"])
def check_payment(payment_id):
    svc = get_services()
    payment = svc.repos.payments.get(payment_id) or abort(404)
    updated = svc.payments.reconcile(payment)
    flash(f"{updated.reference}: {updated.status_label}.", "info")
    return redirect(request.referrer or url_for("office.payments"))


@bp.route("/payments/reconcile", methods=["POST"])
def reconcile_all():
    changed = get_services().payments.reconcile_all()
    flash(f"Checked all pending payments with the gateway. {changed} updated.", "info")
    return redirect(url_for("office.payments", status="processing"))


# ------------------------------------------------------------------ refunds
@bp.route("/refunds")
def refunds():
    repos = get_services().repos
    return render_template("office/refunds.html", pending=repos.refunds.listing(status="pending"),
                           done=repos.refunds.listing(status="completed", limit=50))


@bp.route("/refunds/<int:refund_id>/process", methods=["POST"])
def process_refund(refund_id):
    try:
        refund = get_services().refunds.process(refund_id, current_user())
    except RefundError as exc:
        flash(str(exc), "error")
    else:
        flash(f"Refund {refund.reference} of Rs {refund.amount:,} sent.", "success")
    return redirect(url_for("office.refunds"))


# ------------------------------------------------------------------ students
@bp.route("/students")
def students():
    q = request.args.get("q", "").strip()
    return render_template("office/students.html", q=q,
                           rows=get_services().repos.users.search_students(q))


@bp.route("/students/<int:student_id>")
def student_detail(student_id):
    svc = get_services()
    repos = svc.repos
    student = repos.users.get(student_id)
    if student is None or student.role != "student":
        abort(404)
    semester = repos.semesters.current()
    active = repos.registrations.active_for(student.id, semester.id) if semester else None
    return render_template("office/student_detail.html", student=student, semester=semester,
                           active=active,
                           registrations=repos.registrations.history_for(student.id),
                           payments=repos.payments.history_for(student.id),
                           passes=repos.passes.history_for(student.id),
                           refunds=repos.refunds.listing(student_id=student.id))


@bp.route("/students/<int:student_id>/cancel", methods=["POST"])
def cancel_student(student_id):
    svc = get_services()
    student = svc.repos.users.get(student_id) or abort(404)
    reason = request.form.get("reason", "").strip()
    if not reason:
        flash("Give a reason for the cancellation.", "error")
    else:
        try:
            total = svc.refunds.cancel_and_refund(student, svc.repos.semesters.current(),
                                                  current_user(), reason)
        except RefundError as exc:
            flash(str(exc), "error")
        else:
            flash(f"Transport cancelled for {student.login_id}. Rs {total:,} refunded.", "success")
    return redirect(url_for("office.student_detail", student_id=student_id))


# ------------------------------------------------------------------ roster & reports
@bp.route("/roster")
def roster():
    svc = get_services()
    semester = _semester_or_404()
    all_routes = svc.repos.routes.all()
    route = svc.repos.routes.get(int_or_none(request.args.get("route"))) or \
        (all_routes[0] if all_routes else None)
    if semester is None or route is None:
        return redirect(url_for("office.dashboard"))
    paid, unpaid = svc.reports.roster(route.id, semester.id)

    if request.args.get("format") == "csv":
        rows = [(r["roll_no"], r["full_name"], r["phone"], r["stop_name"], "Paid", r["pass_code"])
                for r in paid]
        rows += [(r["roll_no"], r["full_name"], r["phone"], r["stop_name"], "Unpaid", "") for r in unpaid]
        return csv_response(f"{route.code}_{semester.name}_roster.csv".replace(" ", "_"),
                            ["Roll no", "Name", "Phone", "Stop", "Status", "Pass"], rows)

    return render_template("office/roster.html", semester=semester, route=route, routes=all_routes,
                           paid=paid, unpaid=unpaid)


@bp.route("/reports")
def reports():
    svc = get_services()
    repos = svc.repos
    semester = repos.semesters.get(int_or_none(request.args.get("semester"))) or repos.semesters.current()
    if semester is None:
        return redirect(url_for("office.semester"))
    by_route = svc.reports.collection_by_route(semester.id)
    defaulters = svc.reports.defaulters(semester)
    kind = request.args.get("format")
    slug = semester.name.replace(" ", "_")
    if kind == "collection_csv":
        return csv_response(f"collection_{slug}.csv",
                            ["Route", "Name", "Fee", "Paid students", "Unpaid", "Collected",
                             "Late fees", "Refunded", "Net"],
                            [(r["code"], r["name"], r["fee"], r["paid_count"], r["unpaid_count"],
                              r["collected"], r["late_fees"], r["refunded"], r["net"]) for r in by_route])
    if kind == "defaulters_csv":
        return csv_response(f"defaulters_{slug}.csv",
                            ["Roll no", "Name", "Phone", "Email", "Route", "Stop", "Days late",
                             "Amount due now"],
                            [(d["roll_no"], d["full_name"], d["phone"], d["email"], d["route_code"],
                              d["stop_name"], d["days_late"], d["total_due"]) for d in defaulters])
    totals = {k: sum(r[k] for r in by_route) for k in
              ("paid_count", "unpaid_count", "collected", "late_fees", "refunded", "net")}
    return render_template("office/reports.html", semester=semester, semesters=repos.semesters.all(),
                           by_route=by_route, totals=totals, defaulters=defaulters)


@bp.route("/incidents")
def incidents():
    status = request.args.get("status", "open")
    return render_template("office/incidents.html", status=status,
                           rows=get_services().repos.incidents.listing(status=status or None))


@bp.route("/incidents/<int:incident_id>/close", methods=["POST"])
def close_incident(incident_id):
    get_services().repos.incidents.close(incident_id)
    flash("Report marked as dealt with.", "success")
    return redirect(url_for("office.incidents"))
