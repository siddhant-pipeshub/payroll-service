from datetime import date
from decimal import Decimal

import pytest

from payroll import journal
from payroll.inputs import Input, Inputs
from payroll.models import Employee, PayLine
from payroll.payslip import build_payslip
from payroll.period import Period

NOV = Period(2026, 11)


def emp(ctc, office="BLR", tds="0.10"):
    return Employee("E1", "A", Decimal(ctc), date(2025, 1, 1), office=office, tds_rate=Decimal(tds))


def by_account(postings):
    return {p.name: (p.debit, p.credit) for p in postings}


def balanced(postings):
    return sum(p.debit for p in postings) == sum(p.credit for p in postings)


def test_bengaluru_entry():
    got = by_account(journal.postings([build_payslip(emp(1200000), NOV)]))
    assert got["salaries"] == (Decimal("100000.00"), 0)
    # 4,800 employee PF; employer 1,249.50 EPS + 3,550.50 EPF, 75 EDLI, 200 admin charges
    assert got["provident_fund"] == (0, Decimal("9875.00"))
    assert got["professional_tax"] == (0, Decimal("200.00"))
    assert got["income_tax"] == (0, Decimal("9520.00"))
    assert got["net_pay"] == (0, Decimal("85480.00"))
    assert got["gratuity"] == (0, Decimal("1924.00"))


@pytest.mark.parametrize("office, ctc, claim", [("BLR", 1200000, "INTERNET"), ("LON", 60000, "HOMEWORKING"),
                                                ("YYZ", 96000, "INTERNET")])
def test_entries_balance(office, ctc, claim):
    month = Inputs(NOV, [Input("E1", "BONUS", "SPOT", Decimal(500)), Input("E1", "REIMB", claim, Decimal(20)),
                         Input("E1", "RECOVERY", "ADVANCE", Decimal(250))])
    assert balanced(journal.postings([build_payslip(emp(ctc, office=office, tds="0.20"), NOV, month)]))


def test_bonus_and_reimbursement_accounts():
    month = Inputs(NOV, [Input("E1", "BONUS", "SPOT", Decimal(5000)), Input("E1", "REIMB", "INTERNET", Decimal(1000))])
    got = by_account(journal.postings([build_payslip(emp(1200000), NOV, month)]))
    assert got["bonuses"] == (Decimal("5000.00"), 0) and got["reimbursements"] == (Decimal("1000.00"), 0)


def test_unknown_line_is_an_error():
    with pytest.raises(KeyError, match="no ledger account for payslip line XYZ"):
        journal.account_for(PayLine("XYZ", "Something new", "deduction", Decimal(1)))


def test_export(tmp_path):
    csv = journal.export([build_payslip(emp(1200000), NOV)], "BLR", NOV).splitlines()
    assert csv[0] == "date,entity,account,debit,credit,memo"
    assert csv[1] == "2026-11-30,BLR,6100,100000.00,,Payroll BLR 2026-11: salaries"
