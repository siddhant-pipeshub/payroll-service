from datetime import date
from decimal import Decimal

import pytest

from payroll import employees, payments
from payroll.employees import EmployeeDataError
from payroll.models import Employee
from payroll.payslip import build_payslip
from payroll.period import Period

NOV = Period(2026, 11)


def slip(office="BLR", ctc=1200000, bank=("HDFC0000521", "50100123456789"), name="Asha Rao"):
    emp = Employee("E1", name, Decimal(ctc), date(2025, 1, 1), office=office, tds_rate=Decimal("0.1"),
                   bank_code=bank[0], bank_account=bank[1])
    return build_payslip(emp, NOV)


def test_hdfc_neft_and_rtgs():
    text, missing = payments.build([slip(), slip(ctc=3600000)], "BLR")
    neft, rtgs = text.splitlines()
    assert neft == "N,E1,50100123456789,85480.00,Asha Rao,50200041172093,SALARY 2026-11,30/11/2026,HDFC0000521"
    assert rtgs.startswith("R,") and missing == []


def test_bacs_names_are_cleaned_and_cut():
    text, _ = payments.build([slip("LON", 60000, ("20-32-06", "12345678"), name="Zoë O'Brien-Fitzgerald")], "LON")
    header, row = text.splitlines()
    assert row.split(",")[:3] == ["203206", "12345678", "ZO OBRIEN-FITZGERA"]
    assert row.endswith("LUMENFOLD SAL 11,2026-11-30")


def test_rbc_eft():
    text, _ = payments.build([slip("YYZ", 96000, ("003-00242", "1234567"))], "YYZ")
    assert text.splitlines()[1].startswith("003,00242,1234567,Asha Rao,")


def test_no_bank_details():
    text, missing = payments.build([slip(bank=("", ""))], "BLR")
    assert text == "" and [s.employee.id for s in missing] == ["E1"]


def test_sample_bank_details():
    staff = employees.load()
    assert [e.id for e in staff if not e.bank_account] == ["E1014"]


@pytest.mark.parametrize("office, code, account", [("BLR", "HDFC521", "50100123456789"), ("LON", "203206", "12345678"),
                                                   ("YYZ", "003-00242", "12")])
def test_bad_bank_details(tmp_path, office, code, account):
    path = tmp_path / "e.csv"
    path.write_text("id,name,office,annual_ctc,join_date,exit_date,tds_rate,bank_code,bank_account\n"
                    f"E1,A,{office},1000,2025-01-01,,0.1,{code},{account}\n")
    with pytest.raises(EmployeeDataError, match="bank_"):
        employees.load(path)
