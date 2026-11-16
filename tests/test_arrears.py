from datetime import date
from decimal import Decimal

import pytest

from payroll import arrears, employees
from payroll.models import Employee, Revision
from payroll.payslip import build_payslip, monthly_pay
from payroll.period import Period

NOV, DEC = Period(2026, 11), Period(2026, 12)


def lines(slip):
    return {line.code: line for line in slip.lines}


def revised(paid_from=DEC, effective=date(2026, 10, 1), join=date(2025, 1, 1), office="BLR"):
    r = Revision(effective, Decimal(1200000), Decimal(1440000), paid_from)
    return Employee("E1", "A", Decimal(1440000), join, office=office, revisions=(r,))


def test_ctc_paid_follows_the_revision():
    emp = revised()
    assert emp.ctc_paid_in(NOV) == Decimal(1200000)
    assert emp.ctc_paid_in(DEC) == Decimal(1440000)


def test_revision_arrears_for_the_months_since_it_took_effect():
    slip = build_payslip(revised(), DEC)
    line = lines(slip)["REV_ARR"]
    assert line.label == "Revision arrears 2026-10 to 2026-11"
    assert line.shown == Decimal("40000.00")  # 20,000 more a month, for October and November
    assert lines(slip)["BASIC"].shown == Decimal("48000.00")


def test_arrears_pay_provident_fund_on_their_basic_share():
    with_arrears, without = build_payslip(revised(), DEC), build_payslip(revised(paid_from=Period(2026, 10)), DEC)
    assert lines(with_arrears)["PF"].shown - lines(without)["PF"].shown == Decimal("1920.00")  # 12% of 40% of 40,000


def test_no_arrears_outside_the_month_it_is_first_paid():
    assert "REV_ARR" not in lines(build_payslip(revised(), NOV))
    assert "REV_ARR" not in lines(build_payslip(revised(), Period(2027, 1)))


def test_revision_arrears_skip_months_before_joining():
    emp = revised(join=date(2026, 11, 1))
    assert arrears.revision_arrears(emp, DEC, monthly_pay) == [(NOV, Decimal(20000))]


def test_joiner_after_lock_is_paid_next_month():
    emp = Employee("E1", "A", Decimal(1440000), date(2026, 11, 26))
    assert not arrears.in_payroll(emp, NOV) and arrears.in_payroll(emp, DEC)
    line = lines(build_payslip(emp, DEC))["JOIN_ARR"]
    assert line.label == "Salary for 2026-11 (joined after lock)" and line.shown == Decimal("20000.00")


def test_joiner_before_lock_is_paid_that_month():
    emp = Employee("E1", "A", Decimal(1440000), date(2026, 11, 24))
    assert arrears.in_payroll(emp, NOV) and "JOIN_ARR" not in lines(build_payslip(emp, DEC))


def test_london_arrears_are_taxed():
    slip = build_payslip(revised(office="LON"), DEC)
    assert lines(slip)["REV_ARR"].shown == Decimal("40000.00")


def test_sample_revisions():
    staff = {e.id: e for e in employees.load()}
    assert [r.paid_from for r in staff["E1008"].revisions] == [DEC]
    assert staff["E1001"].revisions == ()


def test_revision_must_end_at_the_employee_files_ctc(tmp_path):
    people = tmp_path / "employees.csv"
    people.write_text("id,name,office,annual_ctc,join_date,exit_date,tds_rate\nE1,A,BLR,1000,2025-01-01,,0.1\n")
    revs = tmp_path / "revisions.csv"
    revs.write_text("employee_id,effective_from,previous_ctc,annual_ctc,paid_from\nE1,2026-10-15,900,1100,2026-09\n")
    with pytest.raises(employees.EmployeeDataError) as err:
        employees.load(people, revs)
    assert [p.split(": ", 1)[1] for p in err.value.problems] == [
        "effective_from must be the 1st of a month", "paid_from 2026-09 is before the revision takes effect"]
    revs.write_text("employee_id,effective_from,previous_ctc,annual_ctc,paid_from\nE1,2026-10-01,900,1100,2026-11\n")
    with pytest.raises(employees.EmployeeDataError, match=r"latest revision \(1100\) is not the CTC in the employee file \(1000\)"):
        employees.load(people, revs)
