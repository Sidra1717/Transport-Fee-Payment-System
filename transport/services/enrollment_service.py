from ..database import transaction


class EnrollmentError(Exception):
    pass


class EnrollmentService:
    """Route selection for a semester, and turning a paid choice into a pass."""

    def __init__(self, repos, pass_service, clock):
        self.repos = repos
        self.passes = pass_service
        self.clock = clock

    def validate_choice(self, semester, route_id, stop_id):
        if semester is None:
            raise EnrollmentError("Transport registration is not open right now.")
        if semester.has_ended(self.clock.today()):
            raise EnrollmentError(f"{semester.name} has ended.")
        route = self.repos.routes.get(route_id) if route_id else None
        if route is None or not route.is_active:
            raise EnrollmentError("Please pick one of the listed routes.")
        stop = self.repos.routes.get_stop(stop_id) if stop_id else None
        if stop is None or stop.route_id != route.id:
            raise EnrollmentError("Please pick a pickup stop on that route.")
        return route, stop

    def choose_route(self, student, semester, route_id, stop_id):
        route, stop = self.validate_choice(semester, route_id, stop_id)
        regs, payments = self.repos.registrations, self.repos.payments

        with transaction(self.repos.conn):
            if regs.active_for(student.id, semester.id):
                raise EnrollmentError("You already have a bus pass for this semester. "
                                      "Use 'Change route' instead.")
            pending = regs.pending_for(student.id, semester.id)
            if pending is None:
                return regs.create(student.id, semester.id, route.id, stop.id, self.clock.now())

            if pending.is_route_change:
                raise EnrollmentError("You have a route change waiting for payment.")
            if payments.live_for(pending.id):
                raise EnrollmentError("A payment for your current choice is being processed, "
                                      "so it can't be changed now.")
            # Changing the choice before paying: the old quote is no longer valid.
            regs.change_choice(pending.id, route.id, stop.id)
            quote = payments.open_quote_for(pending.id)
            if quote:
                payments.mark_expired(quote.id)
            return regs.get(pending.id)

    def activate(self, registration_id):
        """Called once the registration is paid for (or a route change needs no payment).

        For a route change this is where the old pass stops working (constraint B).
        Must be called inside a transaction.
        """
        regs = self.repos.registrations
        reg = regs.get(registration_id)
        if reg.status == "active":
            return reg
        now = self.clock.now()
        if reg.replaces_id:
            old = regs.get(reg.replaces_id)
            if old.status == "active":
                new_route = self.repos.routes.get(reg.route_id)
                regs.end(old.id, "superseded", now)
                self.passes.revoke_for_registration(
                    old.id, f"Route changed to {new_route.code} on {now:%d %b %Y}.")
        regs.activate(reg.id, now)
        self.passes.issue(regs.get(reg.id))
        return regs.get(reg.id)

    def cancel(self, registration, reason):
        """Must be called inside a transaction."""
        now = self.clock.now()
        self.repos.registrations.end(registration.id, "cancelled", now)
        self.passes.revoke_for_registration(registration.id, f"{reason} ({now:%d %b %Y}).")
        quote = self.repos.payments.open_quote_for(registration.id)
        if quote:
            self.repos.payments.mark_expired(quote.id)
