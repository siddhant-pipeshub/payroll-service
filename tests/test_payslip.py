from datetime import date
from decimal import Decimal

import pytest

from payroll import employees
from payroll.models import Employee
from payroll.payslip import build_payslip
from payroll.period import Period

MAR = Period(2026, 3)


def emp(ctc, **kw):
    return Employee("E9", "Test Person", Decimal(ctc), kw.pop("join_date", date(2025, 1, 1)), **kw)


def amounts(slip):
    return {line.code: line.shown for line in slip.lines}


def test_full_month_components():
    slip = build_payslip(emp(1200000, tds_rate=Decimal("0.10")), MAR)
    assert amounts(slip) == {"BASIC": Decimal("40000.00"), "HRA": Decimal("20000.00"), "SPECIAL": Decimal("40000.00"),
                             "PF": Decimal("4800.00"), "PT": Decimal("200.00"), "TDS": Decimal("9520.00")}
    assert slip.net_pay == Decimal("85480.00")


def test_not_employed_in_period():
    with pytest.raises(ValueError):
        build_payslip(emp(1200000, join_date=date(2026, 4, 1)), MAR)


# Totals are rounded once from full precision (money.py), so they can sit a paisa away from a sum of rounded
# figures. That is rounding noise, not an error: allow one minor unit.
ONE_PAISA = Decimal("0.01")


@pytest.mark.parametrize("ctc", ["1412000", "1567300", "2210750", "1104600", "987500", "1835000", "1234567.89"])
@pytest.mark.parametrize("period", [Period(2026, 2), MAR])
def test_net_pay_is_earnings_minus_deductions(ctc, period):
    slip = build_payslip(emp(ctc, tds_rate=Decimal("0.11"), join_date=date(2026, 2, 10)), period)
    assert abs(slip.net_pay - (slip.earnings - slip.deductions)) <= ONE_PAISA


def test_totals_match_the_lines():
    for e in employees.load():
        if e.active_in(MAR):
            slip = build_payslip(e, MAR)
            assert abs(slip.earnings - sum(line.shown for line in slip.lines if line.kind == "earning")) <= ONE_PAISA


def test_joiner_in_a_31_day_month_is_prorated_by_calendar_days():
    # October joiners in Bengaluru: 16/31 and 27/31 of a month, not 16/30 and 27/30 (Ann Garrett's report).
    ananya = build_payslip(emp(1800000, join_date=date(2026, 10, 16)), Period(2026, 10))
    vikram = build_payslip(emp(1350000, join_date=date(2026, 10, 5)), Period(2026, 10))
    assert ananya.earnings == Decimal("77419.35")
    assert vikram.earnings == Decimal("97983.87")


def test_final_settlement_pays_unused_leave():
    leaver = emp(1200000, exit_date=date(2026, 3, 31), unused_leave_days=6)
    assert amounts(build_payslip(leaver, MAR))["LEAVE"] == Decimal("8000.00")  # 40,000 basic / 30 * 6
    assert "LEAVE" not in amounts(build_payslip(emp(1200000), MAR))


def test_london_payslip():
    slip = build_payslip(emp(78000, office="LON", tds_rate=Decimal("0.25")), MAR)
    # NI: 8% of 1,048-4,189 and 2% above; pension: 5% of 520-4,189, before tax
    assert amounts(slip) == {"BASE": Decimal("6500.00"), "TAX": Decimal("1579.14"), "NI": Decimal("297.50"),
                             "PENSION": Decimal("183.45")}
    assert slip.currency == "GBP" and slip.net_pay == Decimal("4439.91")
