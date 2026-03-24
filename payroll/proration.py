"""Pay for a part month: the joining month and the leaving month."""

from datetime import date
from decimal import Decimal

from .period import Period

DAYS_PER_MONTH = 30  # a month counts as 30 days for pro-ration


def prorate_joiner(amount: Decimal, join_date: date, period: Period) -> Decimal:
    """Pay for the joining month: the days from the joining date to the end of the month."""
    days = (period.last - join_date).days + 1
    return amount * days / DAYS_PER_MONTH


def prorate_leaver(amount: Decimal, exit_date: date, period: Period) -> Decimal:
    """Pay for the leaving month: the days from the start of the month to the last working day, out of the
    month's calendar days (Payroll policy: a 28-day February pays 14 days as half a month)."""
    days = (exit_date - period.first).days + 1
    return amount * days / period.days
