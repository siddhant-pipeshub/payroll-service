from datetime import date
from decimal import Decimal

from payroll.period import Period
from payroll.proration import prorate_joiner, prorate_leaver

SEP = Period(2026, 9)


def test_joiner_paid_from_joining_date():
    assert prorate_joiner(Decimal(30000), date(2026, 9, 16), SEP) == Decimal(15000)


def test_leaver_paid_to_last_working_day():
    assert prorate_leaver(Decimal(30000), date(2026, 9, 10), SEP) == Decimal(10000)
