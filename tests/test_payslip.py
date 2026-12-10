from datetime import date
from decimal import Decimal

import pytest

from payroll import employees
from payroll.models import Employee
from payroll.payslip import build_payslip
from payroll.period import Period

MAR = Period(2026, 3)
OCT = Period(2026, 10)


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


def test_final_settlement_pays_unused_leave():
    leaver = emp(1200000, exit_date=date(2026, 3, 31), unused_leave_days=6)
    assert amounts(build_payslip(leaver, MAR))["LEAVE"] == Decimal("8000.00")  # 40,000 basic / 30 * 6
    assert "LEAVE" not in amounts(build_payslip(emp(1200000), MAR))


def test_october_joiner_gross_uses_the_month_s_calendar_days():
    # SRE-961 spot check on the October payroll run: 16/31 and 27/31 of the monthly CTC, not 16/30 and 27/30.
    staff = {e.id: e for e in employees.load()}
    assert build_payslip(staff["E1011"], OCT).earnings == Decimal("77419.35")  # 1,50,000 * 16/31
    assert build_payslip(staff["E1012"], OCT).earnings == Decimal("97983.87")  # 1,12,500 * 27/31


def test_november_joiner_gross_is_unchanged():
    # November has 30 days, so 15/30 is also 15 of the month's calendar days.
    staff = {e.id: e for e in employees.load()}
    assert build_payslip(staff["E1013"], Period(2026, 11)).earnings == Decimal("67500.00")  # 1,35,000 * 15/30


def test_london_payslip():
    slip = build_payslip(emp(78000, office="LON", tds_rate=Decimal("0.25")), MAR)
    # NI: 8% of 1,048-4,189 and 2% above; pension: 5% of 520-4,189, before tax
    assert amounts(slip) == {"BASE": Decimal("6500.00"), "TAX": Decimal("1579.14"), "NI": Decimal("297.50"),
                             "PENSION": Decimal("183.45")}
    assert slip.currency == "GBP" and slip.net_pay == Decimal("4439.91")
