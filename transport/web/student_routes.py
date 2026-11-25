import io

import qrcode
import qrcode.image.svg
from flask import (Blueprint, Response, abort, flash, redirect, render_template,
                   request, url_for)

from ..services.enrollment_service import EnrollmentError
from ..services.payment_gateway import (SANDBOX_HELP, CardPayment, RaastPayment,
                                        WalletPayment)
from ..services.payment_service import PaymentError
from .helpers import current_user, get_services, int_or_none, login_required

bp = Blueprint("student", __name__, url_prefix="/student")

RAAST_BANKS = ["HBL", "Meezan Bank", "UBL", "MCB", "Bank Alfalah", "Allied Bank", "SadaPay", "NayaPay"]


def _semester():
    return get_services().repos.semesters.current()


def _routes_with_stops(routes_repo):
    return [(route, routes_repo.stops(route.id)) for route in routes_repo.all(active_only=True)]


def _qr_svg(text):
    img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode()


@bp.route("/")
@login_required("student")
def dashboard():
    svc = get_services()
    repos, student, semester = svc.repos, current_user(), _semester()
    ctx = {"semester": semester}
    if semester:
        active = repos.registrations.active_for(student.id, semester.id)
        pending = repos.registrations.pending_for(student.id, semester.id)
        ctx.update(active=active, pending=pending)
        if active:
            ctx["active_route"] = repos.routes.get(active.route_id)
            ctx["active_stop"] = repos.routes.get_stop(active.stop_id)
            ctx["bus_pass"] = repos.passes.for_registration(active.id)
        if pending:
            ctx["pending_route"] = repos.routes.get(pending.route_id)
            ctx["pending_stop"] = repos.routes.get_stop(pending.stop_id)
            last = repos.payments.latest_for(pending.id)
            if last and last.status == "processing":
                last = svc.payments.reconcile(last)
            ctx["pending_payment"] = last
            if not pending.is_route_change:
                base, late = svc.payments.price(pending, semester)
                ctx["fee_now"] = {"route_fee": base, "late_fee": late, "total": base + late}
    ctx["recent"] = repos.payments.history_for(student.id)[:5]
    return render_template("student/dashboard.html", **ctx)


@bp.route("/route", methods=["GET", "POST"])
@login_required("student")
def choose_route():
    svc = get_services()
    student, semester = current_user(), _semester()
    if semester and svc.repos.registrations.active_for(student.id, semester.id):
        return redirect(url_for("student.change_route"))

    pending = svc.repos.registrations.pending_for(student.id, semester.id) if semester else None
    if request.method == "POST":
        try:
            svc.enrollment.choose_route(student, semester, int_or_none(request.form.get("route_id")),
                                        int_or_none(request.form.get("stop_id")))
        except EnrollmentError as exc:
            flash(str(exc), "error")
        else:
            return redirect(url_for("student.pay"))

    return render_template("student/choose_route.html", semester=semester,
                           routes=_routes_with_stops(svc.repos.routes), pending=pending,
                           late_fee=svc.fees.late_fee(semester, svc.clock.today()) if semester else 0)


@bp.route("/pay")
@login_required("student")
def pay():
    svc = get_services()
    student, semester = current_user(), _semester()
    pending = svc.repos.registrations.pending_for(student.id, semester.id) if semester else None
    if pending is None:
        flash("Nothing to pay right now.", "info")
        return redirect(url_for("student.dashboard"))
    try:
        payment = svc.payments.quote_for(pending)
    except PaymentError as exc:
        flash(str(exc), "error")
        return redirect(url_for("student.dashboard"))
    if payment.status != "quoted":
        return redirect(url_for("student.payment_status", reference=payment.reference))

    route = svc.repos.routes.get(pending.route_id)
    change_quote = None
    if pending.is_route_change:
        old = svc.repos.registrations.get(pending.replaces_id)
        change_quote = svc.fees.route_change(svc.repos.routes.get(old.route_id).fee, route.fee,
                                             semester, svc.clock.today())
        change_quote.old_route = svc.repos.routes.get(old.route_id)
    raast_payload = f"RAAST|TRANSPORT-OFFICE|{payment.reference}|PKR{payment.amount}"
    return render_template("student/checkout.html", payment=payment, semester=semester,
                           registration=pending, route=route,
                           stop=svc.repos.routes.get_stop(pending.stop_id),
                           change_quote=change_quote, sandbox=SANDBOX_HELP,
                           banks=RAAST_BANKS, providers=WalletPayment.PROVIDERS,
                           raast_qr=_qr_svg(raast_payload), now=svc.clock.now())


@bp.route("/pay/<reference>", methods=["POST"])
@login_required("student")
def submit_payment(reference):
    form = request.form
    method = form.get("method")
    if method == "card":
        instrument = CardPayment(form.get("card_number"), form.get("expiry"), form.get("cvv"),
                                 form.get("holder"))
    elif method == "wallet":
        instrument = WalletPayment(form.get("provider"), form.get("mobile"))
    elif method == "raast":
        instrument = RaastPayment(form.get("bank"))
    else:
        flash("Choose a payment method.", "error")
        return redirect(url_for("student.pay"))

    try:
        payment = get_services().payments.submit(reference, current_user().id, instrument)
    except PaymentError as exc:
        flash(str(exc), "error")
        return redirect(url_for("student.pay"))
    return redirect(url_for("student.payment_status", reference=payment.reference))


def _own_payment(reference):
    payment = get_services().repos.payments.by_reference(reference)
    if payment is None or payment.student_id != current_user().id:
        abort(404)
    return payment


@bp.route("/payments/<reference>")
@login_required("student")
def payment_status(reference):
    svc = get_services()
    payment = svc.payments.reconcile(_own_payment(reference))
    reg = svc.repos.registrations.get(payment.registration_id)
    return render_template("student/payment_status.html", payment=payment,
                           route=svc.repos.routes.get(reg.route_id))


@bp.route("/payments/<reference>/receipt")
@login_required("student")
def receipt(reference):
    svc = get_services()
    payment = _own_payment(reference)
    if payment.status not in ("paid", "refunded"):
        abort(404)
    reg = svc.repos.registrations.get(payment.registration_id)
    return render_template("student/receipt.html", payment=payment, student=current_user(),
                           route=svc.repos.routes.get(reg.route_id),
                           stop=svc.repos.routes.get_stop(reg.stop_id),
                           semester=svc.repos.semesters.get(payment.semester_id),
                           bus_pass=svc.repos.passes.for_registration(reg.id),
                           refunded=svc.repos.refunds.total_for_payment(payment.id))


@bp.route("/pass")
@login_required("student")
def bus_pass():
    svc = get_services()
    student, semester = current_user(), _semester()
    active = svc.repos.registrations.active_for(student.id, semester.id) if semester else None
    if active is None:
        flash("You don't have an active bus pass yet.", "info")
        return redirect(url_for("student.dashboard"))
    the_pass = svc.repos.passes.for_registration(active.id)
    check_url = url_for("staff.check", code=the_pass.code, _external=True)
    return render_template("student/pass.html", bus_pass=the_pass, student=student,
                           semester=semester, route=svc.repos.routes.get(active.route_id),
                           stop=svc.repos.routes.get_stop(active.stop_id),
                           qr_svg=_qr_svg(check_url))


@bp.route("/change-route", methods=["GET", "POST"])
@login_required("student")
def change_route():
    svc = get_services()
    student, semester = current_user(), _semester()
    active = svc.repos.registrations.active_for(student.id, semester.id) if semester else None
    if active is None:
        return redirect(url_for("student.choose_route"))
    pending = svc.repos.registrations.pending_for(student.id, semester.id)

    if request.method == "POST":
        try:
            outcome = svc.route_changes.request(student, semester,
                                                int_or_none(request.form.get("route_id")),
                                                int_or_none(request.form.get("stop_id")))
        except (EnrollmentError, PaymentError) as exc:
            flash(str(exc), "error")
            return redirect(url_for("student.change_route"))

        if outcome.kind == "needs_payment":
            return redirect(url_for("student.pay"))
        if outcome.kind == "stop_only":
            flash("Pickup stop updated. Your pass stays the same.", "success")
        elif outcome.refund:
            flash(f"Route changed. Your old pass no longer works. A refund of Rs {outcome.refund.amount:,} "
                  "has been sent to the transport office for processing.", "success")
        else:
            flash("Route changed. Your old pass no longer works - use the new one below.", "success")
        return redirect(url_for("student.bus_pass"))

    return render_template("student/change_route.html", semester=semester, active=active,
                           current_route=svc.repos.routes.get(active.route_id),
                           current_stop=svc.repos.routes.get_stop(active.stop_id),
                           options=svc.route_changes.options(active, semester),
                           stops={r.id: svc.repos.routes.stops(r.id) for r in svc.repos.routes.all()},
                           pending=pending,
                           pending_route=svc.repos.routes.get(pending.route_id) if pending else None,
                           today=svc.clock.today())


@bp.route("/change-route/cancel", methods=["POST"])
@login_required("student")
def cancel_change():
    svc = get_services()
    try:
        svc.route_changes.cancel_pending(current_user(), _semester())
    except EnrollmentError as exc:
        flash(str(exc), "error")
    else:
        flash("Route change cancelled. Your current pass is unchanged.", "info")
    return redirect(url_for("student.dashboard"))


@bp.route("/history")
@login_required("student")
def history():
    repos = get_services().repos
    student = current_user()
    return render_template("student/history.html",
                           payments=repos.payments.history_for(student.id),
                           passes=repos.passes.history_for(student.id),
                           refunds=repos.refunds.listing(student_id=student.id))
