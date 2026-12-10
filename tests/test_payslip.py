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


# Every line is rounded to the paisa when it is built (money.py), so totals are exact sums of the printed
# lines and net pay is exactly gross earnings minus total deductions. No tolerance: policy §6.
@pytest.mark.parametrize("ctc", ["1412000", "1567300", "2210750", "1104600", "987500", "1835000", "1234567.89"])
@pytest.mark.parametrize("period", [Period(2026, 2), MAR])
def test_net_pay_is_exactly_earnings_minus_deductions(ctc, period):
    slip = build_payslip(emp(ctc, tds_rate=Decimal("0.11"), join_date=date(2026, 2, 10)), period)
    assert slip.net_pay == slip.earnings - slip.deductions


def test_totals_match_the_lines():
    for e in employees.load():
        if e.active_in(MAR):
            slip = build_payslip(e, MAR)
            assert slip.earnings == sum(line.amount for line in slip.lines if line.kind == "earning")
            assert slip.deductions == sum(line.amount for line in slip.lines if line.kind == "deduction")


@pytest.mark.parametrize("ctc,tds_rate,gross,deductions,net_pay", [
    # November 2026 Bengaluru register: policy §6 figures from the bug report's mismatch sheet.
    ("987500", "0.05", "82291.67", "8067.08", "74224.59"),  # E1005 Karthik Reddy
    ("1541000", "0.14", "128416.67", "23479.37", "104937.30"),  # E1022 Aditya Menon
    ("1290400", "0.09", "107533.33", "14575.06", "92958.27"),  # E1037 Pooja Shenoy
    ("2081000", "0.17", "173416.67", "36589.75", "136826.92"),  # E1058 Sanjay Gowda
    ("1650200", "0.12", "137516.67", "22510.70", "115005.97"),  # E1064 Ritu Kapoor
    ("1050100", "0.06", "87508.33", "9398.88", "78109.45"),  # E1071 Naveen Prasad
])
def test_november_register_reconciles_to_the_paisa(ctc, tds_rate, gross, deductions, net_pay):
    slip = build_payslip(emp(ctc, tds_rate=Decimal(tds_rate), join_date=date(2025, 1, 1)), Period(2026, 11))
    assert slip.earnings == Decimal(gross)
    assert slip.deductions == Decimal(deductions)
    assert slip.net_pay == Decimal(net_pay)
    assert slip.net_pay == slip.earnings - slip.deductions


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
