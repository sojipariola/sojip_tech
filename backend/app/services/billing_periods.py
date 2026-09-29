"""How long a billing period lasts, per plan interval."""
from datetime import datetime, timedelta

from app.models.plan import INTERVAL_MONTH, INTERVAL_WEEK, INTERVAL_YEAR, Plan

# Deliberately simple day-count approximations rather than calendar-aware
# month arithmetic (e.g. dateutil's relativedelta) — good enough for a
# subscription period length, and avoids "Jan 31 -> Feb 31 doesn't exist"
# edge cases entirely. A free plan has no interval and no period.
_PERIOD_LENGTH = {
    INTERVAL_WEEK: timedelta(days=7),
    INTERVAL_MONTH: timedelta(days=30),
    INTERVAL_YEAR: timedelta(days=365),
}


def period_for_plan(plan: Plan, start: datetime) -> tuple[datetime | None, datetime | None]:
    if plan.is_free:
        return None, None
    length = _PERIOD_LENGTH.get(plan.billing_interval)
    if length is None:
        # Unknown interval string — don't guess a period length, but
        # don't crash the subscription change over it either.
        return start, None
    return start, start + length
