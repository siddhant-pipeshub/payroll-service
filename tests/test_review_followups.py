"""Edge cases found in review of the arrears, inputs, CPP/EI, ECR, export and Singapore work."""
from datetime import date
from decimal import Decimal

import pytest

from payroll import arrears, ecr, employees, export, inputs
from payroll.inputs import InputsError
from payroll.models import Employee
from payroll.payslip import build_payslip
from payroll.period import Period
from payroll.rates import canada

CENT = Decimal("0.01")
NOV, DEC = Period(2026, 11), Period(2026, 12)
INPUTS_HEADER = "employee_id,type,code,amount,note\n"


def deductions(slip):
    return {line.code: line.shown for line in slip.lines if line.kind == "deduction"}


def test_joiner_who_also_leaves_after_the_lock_is_paid_that_month():
    emp = Employee("E1", "A", Decimal(1440000), date(2026, 11, 26), exit_date=date(2026, 11, 30))
    assert arrears.in_payroll(emp, NOV) and not arrears.joined_after_lock(emp, NOV)


def test_deferred_joiners_inputs_go_in_the_next_month(tmp_path):
    staff = [Employee("E1", "A", Decimal(1440000), date(2026, 11, 26))]
    (tmp_path / "2026-11.csv").write_text(INPUTS_HEADER + "E1,BONUS,JOINING,50000,\n")
    with pytest.raises(InputsError, match="joined after the lock and is first paid in 2026-12: move this row to 2026-12.csv"):
        inputs.load(tmp_path / "2026-11.csv", NOV, staff)


def test_canadian_year_to_date_counts_earlier_bonuses(tmp_path):
    emp = Employee("E3", "A", Decimal(96000), date(2025, 1, 1), office="YYZ")
    (tmp_path / "2026-01.csv").write_text(INPUTS_HEADER + "E3,BONUS,RETENTION,10000,\n")
    slips = [build_payslip(emp, Period(2026, m), inputs.load(tmp_path / f"2026-{m:02d}.csv", Period(2026, m), [emp]))
             for m in range(1, 13)]
    r = canada(DEC)
    assert sum(deductions(s).get("CPP", 0) for s in slips) == r.cpp_max.quantize(CENT)
    assert sum(deductions(s).get("EI", 0) for s in slips) == r.ei_max.quantize(CENT)
    employer_ei = sum(line.shown for s in slips for line in s.employer if line.code == "ER_EI")
    assert employer_ei == (r.ei_max.quantize(CENT) * r.ei_employer_multiple).quantize(CENT)


def test_year_to_date_reads_the_default_inputs_folder_without_inputs(tmp_path, monkeypatch):
    from payroll import payslip
    emp = Employee("E3", "A", Decimal(96000), date(2025, 1, 1), office="YYZ")
    (tmp_path / "2026-01.csv").write_text(INPUTS_HEADER + "E3,BONUS,RETENTION,10000,\n")
    monkeypatch.setattr(payslip, "INPUTS_DIR", tmp_path)
    jan = build_payslip(emp, Period(2026, 1), inputs.load(tmp_path / "2026-01.csv", Period(2026, 1), [emp]))
    later = [build_payslip(emp, Period(2026, m)) for m in range(2, 13)]  # no inputs passed
    total_ei = deductions(jan)["EI"] + sum(deductions(s).get("EI", 0) for s in later)
    assert total_ei == canada(DEC).ei_max.quantize(CENT)


def test_canadian_year_to_date_counts_earlier_arrears():
    from payroll.models import Revision
    r = Revision(date(2026, 10, 1), Decimal(72000), Decimal(84000), NOV)
    emp = Employee("E3", "A", Decimal(84000), date(2025, 1, 1), office="YYZ", revisions=(r,))
    slips = [build_payslip(emp, Period(2026, m)) for m in range(1, 13)]
    assert sum(deductions(s).get("EI", 0) for s in slips) == canada(DEC).ei_max.quantize(CENT)


def test_revisions_must_be_paid_in_order(tmp_path):
    people = tmp_path / "employees.csv"
    people.write_text("id,name,office,annual_ctc,join_date,exit_date,tds_rate\nE1,A,BLR,1440000,2025-01-01,,0.1\n")
    revs = tmp_path / "revisions.csv"
    revs.write_text("employee_id,effective_from,previous_ctc,annual_ctc,paid_from\n"
                    "E1,2026-10-01,1200000,1320000,2026-12\nE1,2026-11-01,1320000,1440000,2026-11\n")
    with pytest.raises(employees.EmployeeDataError, match="paid from 2026-11, before the one from 2026-10-01"):
        employees.load(people, revs)


def test_revision_paid_after_leaving_is_rejected(tmp_path):
    people = tmp_path / "employees.csv"
    people.write_text("id,name,office,annual_ctc,join_date,exit_date,tds_rate\nE1,A,BLR,1440000,2025-01-01,2026-11-20,0.1\n")
    revs = tmp_path / "revisions.csv"
    revs.write_text("employee_id,effective_from,previous_ctc,annual_ctc,paid_from\nE1,2026-10-01,1200000,1440000,2026-12\n")
    with pytest.raises(employees.EmployeeDataError, match="after the leaving month"):
        employees.load(people, revs)


def test_challan_counts_only_members_in_the_return():
    with_uan = build_payslip(Employee("E1", "A", Decimal(1200000), date(2025, 1, 1), uan="100000000001"), NOV)
    without = build_payslip(Employee("E2", "B", Decimal(1200000), date(2025, 1, 1)), NOV)
    assert ecr.totals([with_uan, without])["ac1_epf"] == ecr.totals([with_uan])["ac1_epf"] == 8350
    _, warnings = ecr.build([without])
    assert "supplementary ECR for 2026-11" in warnings[0]


@pytest.mark.parametrize("emp_id", ["../outside", "a/b", "E 1"])
def test_ids_that_read_as_paths_are_rejected(tmp_path, emp_id):
    path = tmp_path / "e.csv"
    path.write_text(f"id,name,office,annual_ctc,join_date,exit_date,tds_rate\n{emp_id},A,BLR,1000,2025-01-01,,0.1\n")
    with pytest.raises(employees.EmployeeDataError, match="may only have letters, digits"):
        employees.load(path)


def test_export_never_writes_outside_its_directory(tmp_path):
    slip = build_payslip(Employee("../x", "A", Decimal(1200000), date(2025, 1, 1)), NOV)
    with pytest.raises(ValueError, match="would write outside"):
        export.write_all([slip], tmp_path / "out", "json")
    assert not (tmp_path / "x-2026-11.json").exists()


@pytest.mark.parametrize("residency, problem", [("pr1", "graduated CPF rates"), ("pr2", "graduated CPF rates"),
                                               ("pr", "residency must be one of")])
def test_singapore_prs_must_say_their_year(tmp_path, residency, problem):
    path = tmp_path / "e.csv"
    path.write_text("id,name,office,annual_ctc,join_date,exit_date,tds_rate,residency,date_of_birth\n"
                    f"E1,A,SIN,96000,2026-12-01,,0,{residency},1990-01-01\n")
    with pytest.raises(employees.EmployeeDataError, match=problem):
        employees.load(path)


def test_third_year_pr_pays_full_rates():
    pr = Employee("E4", "A", Decimal(96000), date(2026, 1, 1), office="SIN", date_of_birth=date(1990, 1, 1),
                  residency="pr3")
    assert deductions(build_payslip(pr, DEC)) == {"CPF": Decimal("1600.00")}  # 20% of 8,000


def test_singapore_bonuses_are_rejected(tmp_path):
    staff = [e for e in employees.load() if e.id == "E4001"]
    (tmp_path / "2026-12.csv").write_text(INPUTS_HEADER + "E4001,BONUS,RETENTION,1000,\n")
    with pytest.raises(InputsError, match="bonuses in Singapore are not supported yet"):
        inputs.load(tmp_path / "2026-12.csv", DEC, staff)
