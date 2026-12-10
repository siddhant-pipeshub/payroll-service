"""Pay for a part month (the joining and leaving months) and leave encashment."""

from datetime import date
from decimal import Decimal

from .period import Period

DAYS_PER_MONTH = 30  # Payroll policy §4: one day's pay is monthly basic / 30, whatever the month's length


def prorate_joiner(amount: Decimal, join_date: date, period: Period) -> Decimal:
    """Pay for the joining month: the days from the joining date to the end of the month, out of the month's
    calendar days (Payroll policy §3: joining on 16 October pays 16 days out of 31)."""
    days = (period.last - join_date).days + 1
    return amount * days / period.days


def prorate_leaver(amount: Decimal, exit_date: date, period: Period) -> Decimal:
    """Pay for the leaving month: the days from the start of the month to the last working day, out of the
    month's calendar days (Payroll policy: a 28-day February pays 14 days as half a month)."""
    days = (exit_date - period.first).days + 1
    return amount * days / period.days


def leave_encashment(monthly_basic: Decimal, days: int) -> Decimal:
    """Unused earned leave paid out in the final settlement: one day's pay per day of leave."""
    return monthly_basic / DAYS_PER_MONTH * days
