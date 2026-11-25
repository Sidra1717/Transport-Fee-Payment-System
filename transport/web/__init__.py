from flask import redirect, render_template, url_for

from . import helpers
from .auth_routes import bp as auth_bp
from .office_routes import bp as office_bp
from .staff_routes import bp as staff_bp
from .student_routes import bp as student_bp


def register_web(app):
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(office_bp)
    app.register_blueprint(staff_bp)

    app.before_request(helpers.check_csrf)
    app.teardown_appcontext(helpers.close_connection)
    app.context_processor(helpers.template_globals)

    app.add_template_filter(helpers.money, "money")
    app.add_template_filter(helpers.nice_date, "nice_date")
    app.add_template_filter(helpers.nice_datetime, "nice_datetime")

    @app.route("/")
    def index():
        user = helpers.current_user()
        if user:
            return redirect(url_for(user.home_endpoint))
        return redirect(url_for("auth.login"))

    @app.errorhandler(403)
    def forbidden(_):
        return render_template("error.html", code=403, title="Not allowed",
                               message="Your account doesn't have access to this page."), 403

    @app.errorhandler(404)
    def not_found(_):
        return render_template("error.html", code=404, title="Page not found",
                               message="The page you asked for doesn't exist."), 404

    @app.errorhandler(400)
    def bad_request(_):
        return render_template("error.html", code=400, title="Form expired",
                               message="The form was out of date. Go back, refresh and try again."), 400
