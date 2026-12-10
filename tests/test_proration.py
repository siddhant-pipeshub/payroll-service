from datetime import date
from decimal import Decimal

from payroll.period import Period
from payroll.proration import leave_encashment, prorate_joiner, prorate_leaver

SEP = Period(2026, 9)


def test_joiner_paid_from_joining_date():
    assert prorate_joiner(Decimal(30000), date(2026, 9, 16), SEP) == Decimal(15000)


def test_joiner_in_a_31_day_month_counts_calendar_days():
    # A joiner in October pays out of 31 days, not 30: 12 of 31 days is 12,000 of 31,000.
    assert prorate_joiner(Decimal(31000), date(2026, 10, 20), Period(2026, 10)) == Decimal(12000)


def test_joiner_in_february_counts_calendar_days():
    # Half of a 28-day February is 14 days, not 15: 14 of 28 days is 14,000 of 28,000.
    assert prorate_joiner(Decimal(28000), date(2026, 2, 15), Period(2026, 2)) == Decimal(14000)


def test_leaver_paid_to_last_working_day():
    assert prorate_leaver(Decimal(30000), date(2026, 9, 10), SEP) == Decimal(10000)


def test_leaver_in_february_counts_calendar_days():
    # Farhan's final settlement (SRE-958): last day 14 Feb 2026 is half of a 28-day month, not 14/30.
    assert prorate_leaver(Decimal(28000), date(2026, 2, 14), Period(2026, 2)) == Decimal(14000)


def test_leaver_in_a_31_day_month():
    assert prorate_leaver(Decimal(31000), date(2026, 3, 20), Period(2026, 3)) == Decimal(20000)


def test_leave_encashment_is_basic_over_30_per_day():
    # Payroll policy §4: a 30th of monthly basic per day, in a 28-day month too.
    assert leave_encashment(Decimal(40000), 9) == Decimal(12000)
