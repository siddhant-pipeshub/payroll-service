from datetime import date
from decimal import Decimal

import pytest

from payroll import employees, inputs
from payroll.inputs import Inputs, InputsError
from payroll.models import Employee
from payroll.payslip import build_payslip
from payroll.period import Period
from payroll.reimbursements import approve

DEC = Period(2026, 12)
BLR = Employee("E1", "A", Decimal(1200000), date(2025, 1, 1), tds_rate=Decimal("0.10"))
LON = Employee("E2", "B", Decimal(60000), date(2025, 1, 1), office="LON", tds_rate=Decimal("0.20"))


def month(*rows):
    return Inputs(DEC, [inputs.Input(*r[:3], Decimal(r[3])) for r in rows])


def lines(slip):
    return {line.code: line.shown for line in slip.lines}


def test_no_inputs_changes_nothing():
    assert build_payslip(BLR, DEC, month()) == build_payslip(BLR, DEC)


def test_bonus_is_taxed_but_not_part_of_basic():
    plain, bonus = build_payslip(BLR, DEC), build_payslip(BLR, DEC, month(("E1", "BONUS", "SPOT", "10000")))
    assert lines(bonus)["BONUS_SPOT"] == Decimal("10000.00")
    assert lines(bonus)["PF"] == lines(plain)["PF"]
    assert lines(bonus)["TDS"] - lines(plain)["TDS"] == Decimal("1000.00")


def test_reimbursement_is_capped_and_not_taxed():
    slip = build_payslip(BLR, DEC, month(("E1", "REIMB", "INTERNET", "900"), ("E1", "REIMB", "INTERNET", "800")))
    assert lines(slip)["REIMB_INTERNET"] == Decimal("1500.00")
    assert lines(slip)["TDS"] == lines(build_payslip(BLR, DEC))["TDS"]
    assert month(("E1", "REIMB", "INTERNET", "1700")).for_employee(BLR).rejected == [
        "E1: Internet reimbursement claimed 1700, paid 1500 (monthly cap 1500)"]


def test_recoveries():
    plain = lines(build_payslip(BLR, DEC))
    advance = lines(build_payslip(BLR, DEC, month(("E1", "RECOVERY", "ADVANCE", "5000"))))
    assert advance["REC_ADVANCE"] == Decimal("5000.00") and advance["TDS"] == plain["TDS"]
    overpay = lines(build_payslip(BLR, DEC, month(("E1", "RECOVERY", "OVERPAY", "5000"))))
    assert plain["TDS"] - overpay["TDS"] == Decimal("500.00")


def test_london_bonus_pays_ni_and_pension():
    plain, bonus = lines(build_payslip(LON, DEC)), lines(build_payslip(LON, DEC, month(("E2", "BONUS", "SPOT", "1000"))))
    assert bonus["NI"] > plain["NI"] and bonus["PENSION"] >= plain["PENSION"]


def test_taxable_reimbursement():
    adj = month(("E1", "REIMB", "LEARNING", "4000")).for_employee(BLR)
    assert adj.taxable == Decimal(4000)


def test_approve_unknown_category():
    with pytest.raises(KeyError):
        approve("LON", [("INTERNET", Decimal(10))])


def test_sample_december_inputs_load():
    staff = employees.load()
    dec = inputs.load(inputs.path_for(DEC), DEC, staff)
    assert len(dec.rows) == 12
    assert inputs.load(inputs.path_for(Period(2026, 11)), Period(2026, 11), staff).rows == []


@pytest.mark.parametrize("row, problem", [
    ("E9999,BONUS,SPOT,10,", "unknown employee 'E9999'"),
    ("E1001,GIFT,SPOT,10,", "unknown type 'GIFT'"),
    ("E2001,REIMB,INTERNET,10,", "unknown REIMB code 'INTERNET' for LON"),
    ("E1001,BONUS,SPOT,-10,", "amount must be positive"),
    ("E1001,BONUS,SPOT,ten,", "amount 'ten' is not a number"),
    ("E1007,BONUS,SPOT,10,", "E1007 is not employed in 2026-12"),
])
def test_bad_inputs(tmp_path, row, problem):
    path = tmp_path / "2026-12.csv"
    path.write_text("employee_id,type,code,amount,note\n" + row + "\n")
    with pytest.raises(InputsError, match=problem):
        inputs.load(path, DEC, employees.load())
