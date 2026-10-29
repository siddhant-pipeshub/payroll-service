from datetime import date
from decimal import Decimal

import pytest

from payroll import employees
from payroll.employees import EmployeeDataError

HEADER = "id,name,office,annual_ctc,join_date,exit_date,tds_rate,unused_leave_days\n"


def write(tmp_path, rows: str):
    path = tmp_path / "employees.csv"
    path.write_text(HEADER + rows)
    return path


def test_sample_file_loads():
    staff = employees.load()
    assert len({e.id for e in staff}) == len(staff)
    farhan = next(e for e in staff if e.id == "E1007")
    assert farhan.exit_date == date(2026, 2, 14) and farhan.unused_leave_days == 9


def test_good_row(tmp_path):
    (emp,) = employees.load(write(tmp_path, "E1,A Person,LON,64000,2026-01-05,,0.2,\n"))
    assert emp.office == "LON" and emp.annual_ctc == Decimal(64000) and emp.exit_date is None


@pytest.mark.parametrize("row, problem", [
    ("E1,A,XYZ,1000,2026-01-01,,0.1,", "unknown office 'XYZ'"),
    ("E1,A,BLR,abc,2026-01-01,,0.1,", "annual_ctc 'abc' is not a number"),
    ("E1,A,BLR,-5,2026-01-01,,0.1,", "annual_ctc must be positive"),
    ("E1,A,BLR,1000,01/02/2026,,0.1,", "join_date '01/02/2026' is not a date"),
    ("E1,A,BLR,1000,,,0.1,", "join_date is empty"),
    ("E1,A,BLR,1000,2026-03-01,2026-02-01,0.1,", "exit_date 2026-02-01 is before join_date 2026-03-01"),
    ("E1,A,BLR,1000,2026-01-01,,12,", "tds_rate 12 must be a share between 0 and 1"),
    ("E1,A,BLR,1000,2026-01-01,,0.1,2.5", "unused_leave_days '2.5' must be a whole number"),
])
def test_bad_rows_are_reported_with_their_line(tmp_path, row, problem):
    with pytest.raises(EmployeeDataError) as err:
        employees.load(write(tmp_path, row + "\n"))
    (only,) = err.value.problems
    assert only.startswith("line 2 (E1): ") and problem in only


def test_every_problem_is_reported_at_once(tmp_path):
    path = write(tmp_path, "E1,A,BLR,1000,2026-01-01,,0.1,\nE2,B,XYZ,1000,2026-01-01,,0.1,\nE1,C,BLR,1000,2026-01-01,,0.1,\n")
    with pytest.raises(EmployeeDataError) as err:
        employees.load(path)
    assert [p.split(":")[0] for p in err.value.problems] == ["line 3 (E2)", "line 4 (E1)"]
    assert "duplicate id, first on line 2" in err.value.problems[1]


def test_missing_column(tmp_path):
    path = tmp_path / "employees.csv"
    path.write_text("id,name,office\nE1,A,BLR\n")
    with pytest.raises(EmployeeDataError, match="missing column"):
        employees.load(path)
