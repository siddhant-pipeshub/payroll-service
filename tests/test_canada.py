from datetime import date
from decimal import Decimal

from payroll.countries import canada
from payroll.models import Employee
from payroll.payslip import build_payslip
from payroll.period import Period
from payroll.rates import canada as rates

CENT = Decimal("0.01")
R26 = rates(Period(2026, 1))


def toronto(ctc, join=date(2024, 1, 1)):
    return Employee("E3", "A", Decimal(ctc), join, office="YYZ", tds_rate=Decimal("0.25"))


def deductions(slip):
    return {line.code: line.shown for line in slip.lines if line.kind == "deduction"}


def test_annual_maximums():
    assert R26.cpp_max.quantize(CENT) == Decimal("4230.45")
    assert R26.cpp2_max == Decimal("416.00")
    assert R26.ei_max.quantize(CENT) == Decimal("1123.07")


def test_first_month():
    d = deductions(build_payslip(toronto(96000), Period(2026, 1)))
    assert d == {"TAX": Decimal("2000.00"), "CPP": Decimal("458.65"), "EI": Decimal("130.40")}


def test_contributions_stop_at_the_annual_maximum():
    emp = toronto(112000)
    months = [Period(2026, m) for m in range(1, 13)]
    slips = [deductions(build_payslip(emp, p)) for p in months]
    assert sum(s.get("CPP", 0) for s in slips) == R26.cpp_max.quantize(CENT)
    assert sum(s.get("EI", 0) for s in slips) == R26.ei_max.quantize(CENT)
    assert sum(s.get("CPP2", 0) for s in slips) == R26.cpp2_max
    assert "CPP" not in slips[-1] and "EI" not in slips[-1] and "CPP2" not in slips[-1]


def test_cpp2_only_between_the_maximums():
    emp = toronto(60000)
    assert all("CPP2" not in deductions(build_payslip(emp, Period(2026, m))) for m in range(1, 13))


def test_year_to_date_starts_in_january_or_the_joining_month():
    emp = toronto(96000, join=date(2026, 7, 1))
    ytd = canada.year_to_date(emp, Period(2026, 9), lambda p: Decimal(8000))
    assert ytd.earnings == Decimal(16000)  # July and August only
    assert canada.year_to_date(emp, Period(2026, 1), lambda p: Decimal(8000)).earnings == 0


def test_employer_matches_cpp_and_pays_more_ei():
    emp = toronto(96000)
    er = {code: amount for code, _, amount in canada.employer_lines(emp, Period(2026, 1), Decimal(8000), lambda p: 0)}
    assert er["ER_CPP"].quantize(CENT) == Decimal("458.65")
    assert er["ER_EI"].quantize(CENT) == Decimal("182.56")
