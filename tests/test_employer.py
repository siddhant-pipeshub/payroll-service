from datetime import date
from decimal import Decimal

from payroll.countries import india
from payroll.models import Employee
from payroll.payslip import build_payslip
from payroll.period import Period

NOV = Period(2026, 11)


def employer(slip):
    return {line.code: line.shown for line in slip.employer}


def test_india_pension_scheme_is_capped_at_the_wage_ceiling():
    got = {code: round(amount, 2) for code, _, amount in india.employer_lines(Decimal(4800))}  # PF on 40,000 basic
    assert got == {"ER_EPS": Decimal("1249.50"), "ER_EPF": Decimal("3550.50"), "ER_EDLI": Decimal("75.00"),
                   "ER_PF_ADMIN": Decimal("200.00"), "ER_GRATUITY": Decimal("1924.00")}


def test_india_below_the_ceiling():
    got = {code: round(amount, 2) for code, _, amount in india.employer_lines(Decimal(1200))}  # 10,000 basic
    assert got["ER_EPS"] == Decimal("833.00") and got["ER_EPF"] == Decimal("367.00")


def test_employer_costs_are_not_on_the_payslip_totals():
    slip = build_payslip(Employee("E1", "A", Decimal(1200000), date(2025, 1, 1), tds_rate=Decimal("0.1")), NOV)
    assert slip.net_pay == Decimal("85480.00")
    assert sum(employer(slip).values()) == Decimal("6999.00")


def test_london_and_toronto():
    lon = build_payslip(Employee("E2", "B", Decimal(60000), date(2025, 1, 1), office="LON"), NOV)
    assert employer(lon) == {"ER_NI": Decimal("687.45"), "ER_PENSION": Decimal("110.07")}
    yyz = build_payslip(Employee("E3", "C", Decimal(60000), date(2026, 11, 1), office="YYZ"), NOV)
    assert employer(yyz) == {"ER_CPP": Decimal("280.15"), "ER_EI": Decimal("114.10")}
