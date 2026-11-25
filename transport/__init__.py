from flask import Flask

from .clock import SystemClock
from .config import Config
from .database import Database
from .services.payment_gateway import MockPaymentGateway


def create_app(config_object=None, clock=None, **overrides):
    app = Flask(__name__)
    app.config.from_object(config_object or Config)
    app.config.update(overrides)

    database = Database(app.config["DATABASE"])
    database.initialise()
    clock = clock or SystemClock()

    app.extensions["db"] = database
    app.extensions["clock"] = clock
    app.extensions["gateway"] = MockPaymentGateway(database, clock,
                                                   delay=app.config["MOCK_GATEWAY_DELAY"],
                                                   settle_seconds=app.config["MOCK_SETTLE_SECONDS"])

    from .web import register_web
    register_web(app)

    from .cli import register_cli
    register_cli(app)
    return app
