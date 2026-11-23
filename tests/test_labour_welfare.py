from datetime import date
from decimal import Decimal

from payroll import journal
from payroll.models import Employee
from payroll.payslip import build_payslip
from payroll.period import Period


def slip(period, office="BLR"):
    return build_payslip(Employee("E1", "A", Decimal(1200000), date(2025, 1, 1), office=office), period)


def codes(lines):
    return {line.code: line.shown for line in lines}


def test_karnataka_lwf_in_december_only():
    dec = slip(Period(2026, 12))
    assert codes(dec.lines)["LWF"] == Decimal("50.00") and codes(dec.employer)["ER_LWF"] == Decimal("100.00")
    assert "LWF" not in codes(slip(Period(2026, 11)).lines)


def test_not_outside_india():
    assert "LWF" not in codes(slip(Period(2026, 12), office="LON").lines)


def test_lwf_in_the_journal():
    got = {p.name: p.credit for p in journal.postings([slip(Period(2026, 12))])}
    assert got["labour_welfare"] == Decimal("150.00")
