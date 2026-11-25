from datetime import datetime, timedelta


class Clock:
    """Single place the app asks for the current time.

    Having this as an object means tests can swap in a FixedClock and
    check things like late fees and expired passes without waiting days.
    """

    def now(self) -> datetime:
        raise NotImplementedError

    def today(self):
        return self.now().date()


class SystemClock(Clock):
    def now(self):
        return datetime.now().replace(microsecond=0)


class FixedClock(Clock):
    def __init__(self, moment: datetime):
        self._moment = moment

    def now(self):
        return self._moment

    def set(self, moment: datetime):
        self._moment = moment

    def advance(self, **kwargs):
        self._moment = self._moment + timedelta(**kwargs)
