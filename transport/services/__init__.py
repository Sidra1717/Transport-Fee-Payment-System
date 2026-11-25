from ..repositories import Repositories
from .auth_service import AuthService
from .enrollment_service import EnrollmentService
from .fee_calculator import FeeCalculator
from .pass_service import PassService
from .payment_service import PaymentService
from .refund_service import RefundService
from .report_service import ReportService
from .route_change_service import RouteChangeService


class Services:
    """Builds every service for one database connection.

    The web layer creates one of these per request; tests and the seed
    script create their own.
    """

    def __init__(self, conn, clock, gateway, config):
        self.conn = conn
        self.clock = clock
        self.config = config
        self.repos = Repositories(conn)
        self.fees = FeeCalculator()
        self.auth = AuthService(self.repos, clock, config)
        self.passes = PassService(self.repos, clock, config["PASS_SIGNING_KEY"])
        self.enrollment = EnrollmentService(self.repos, self.passes, clock)
        self.payments = PaymentService(self.repos, gateway, self.fees, self.enrollment, clock, config)
        self.refunds = RefundService(self.repos, gateway, self.enrollment, clock)
        self.route_changes = RouteChangeService(self.repos, self.fees, self.enrollment,
                                                self.payments, self.refunds, clock)
        self.reports = ReportService(conn, self.fees, clock)
