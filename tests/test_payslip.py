from datetime import date
from decimal import Decimal

from payroll.models import Employee
from payroll.payslip import build_payslip
from payroll.period import Period

MAR = Period(2026, 3)


def emp(ctc, **kw):
    return Employee("E9", "Test Person", Decimal(ctc), kw.pop("join_date", date(2025, 1, 1)), **kw)


def amounts(slip):
    return {line.code: line.amount for line in slip.lines}


def test_full_month_components():
    slip = build_payslip(emp(1200000, tds_rate=Decimal("0.10")), MAR)
    assert amounts(slip) == {"BASIC": Decimal("40000.00"), "HRA": Decimal("20000.00"), "SPECIAL": Decimal("40000.00"),
                             "PF": Decimal("4800.00"), "PT": Decimal("200.00"), "TDS": Decimal("9520.00")}
    assert slip.net_pay == Decimal("85480.00")


def test_not_employed_in_period():
    import pytest

    with pytest.raises(ValueError):
        build_payslip(emp(1200000, join_date=date(2026, 4, 1)), MAR)
