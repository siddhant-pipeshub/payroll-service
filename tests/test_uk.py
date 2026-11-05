from datetime import date
from decimal import Decimal

import pytest

from payroll.countries import uk
from payroll.models import Employee
from payroll.period import Period
from payroll.rates import uk as uk_rates

APR, MAR = Period(2026, 4), Period(2026, 3)


@pytest.mark.parametrize("pay, ni", [
    ("900", "0"),  # below the primary threshold
    ("1048", "0"),
    ("2048", "80.00"),  # 8% of 1,000
    ("4189", "251.28"),  # 8% of 3,141: the whole main band
    ("5189", "271.28"),  # plus 2% of 1,000
])
def test_employee_ni(pay, ni):
    assert uk.employee_ni(Decimal(pay), APR).quantize(Decimal("0.01")) == Decimal(ni)


@pytest.mark.parametrize("pay, qe", [("400", "0"), ("2520", "2000"), ("9000", "3669")])
def test_qualifying_earnings(pay, qe):
    assert uk.qualifying_earnings(Decimal(pay), APR) == Decimal(qe)


def test_pension_comes_off_before_tax():
    emp = Employee("E1", "A", Decimal(36000), date(2025, 1, 1), office="LON", tds_rate=Decimal("0.20"))
    earnings, deductions = uk.lines(emp, APR, Decimal(3000))
    got = {code: amount for code, _, amount in deductions}
    assert got["PENSION"] == Decimal("124.00")  # 5% of 3,000 - 520
    assert got["TAX"] == (Decimal(3000) - got["PENSION"]) * Decimal("0.20")


def test_no_pension_line_below_the_band():
    emp = Employee("E1", "A", Decimal(6000), date(2025, 1, 1), office="LON")
    _, deductions = uk.lines(emp, APR, Decimal(500))
    assert [code for code, _, _ in deductions] == ["TAX", "NI"]


def test_employer_costs():
    emp = Employee("E1", "A", Decimal(60000), date(2025, 1, 1), office="LON")
    got = {code: amount for code, _, amount in uk.employer_lines(emp, APR, Decimal(5000))}
    assert got == {"ER_NI": Decimal("687.45"), "ER_PENSION": Decimal("110.07")}


def test_tax_year_starts_in_april():
    assert uk_rates(MAR) is uk_rates(Period(2025, 4))
    assert uk_rates(Period(2025, 3)).ni_employer_rate == Decimal("0.138")  # 2024/25, before the April 2025 rise
    with pytest.raises(LookupError, match="2023/24"):
        uk_rates(Period(2024, 3))
