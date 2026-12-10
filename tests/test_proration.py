from datetime import date
from decimal import Decimal

from payroll.models import Employee
from payroll.money import to_minor
from payroll.payslip import build_payslip
from payroll.period import Period
from payroll.proration import leave_encashment, prorate_joiner, prorate_leaver

SEP = Period(2026, 9)
OCT = Period(2026, 10)
NOV = Period(2026, 11)


def test_joiner_paid_from_joining_date():
    assert prorate_joiner(Decimal(30000), date(2026, 9, 16), SEP) == Decimal(15000)


def test_joiner_in_a_31_day_month_counts_calendar_days():
    # Ann Garrett's October joiners: 31-day month, so 16/31 and 27/31 rather than /30.
    assert to_minor(prorate_joiner(Decimal(150000), date(2026, 10, 16), OCT)) == Decimal("77419.35")
    assert to_minor(prorate_joiner(Decimal(112500), date(2026, 10, 5), OCT)) == Decimal("97983.87")


def test_joiner_in_february_counts_calendar_days():
    assert prorate_joiner(Decimal(28000), date(2026, 2, 10), Period(2026, 2)) == Decimal(19000)


def test_joiner_in_a_leap_february_counts_calendar_days():
    assert prorate_joiner(Decimal(29000), date(2028, 2, 10), Period(2028, 2)) == Decimal(20000)


def test_joiner_in_a_30_day_month_is_unchanged():
    # Nisha Bhat joined 16 November; 15/30 is the same as 15 of the month's 30 calendar days.
    assert to_minor(prorate_joiner(Decimal(135000), date(2026, 11, 16), NOV)) == Decimal("67500.00")


def test_october_joiner_gross_on_the_payslip_matches_the_policy():
    slip = build_payslip(Employee("E1011", "Ananya Rao", Decimal(1800000), date(2026, 10, 16)), OCT)
    assert slip.earnings == Decimal("77419.35")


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
