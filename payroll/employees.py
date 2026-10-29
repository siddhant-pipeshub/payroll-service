"""Read employees from a CSV file (data/sample_employees.csv has the columns) and check them before a run."""

import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .models import Employee
from .offices import OFFICES

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample_employees.csv"

REQUIRED = ("id", "name", "office", "annual_ctc", "join_date", "exit_date", "tds_rate")


class EmployeeDataError(ValueError):
    """The employee file has problems; `problems` lists each one with its line number."""

    def __init__(self, path: Path, problems: list[str]):
        self.problems = problems
        super().__init__(f"{path}: {len(problems)} problem(s)\n" + "\n".join(f"  {p}" for p in problems))


def _date(row: dict, column: str, problems: list[str], where: str) -> date | None:
    text = (row.get(column) or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        problems.append(f"{where}: {column} {text!r} is not a date (YYYY-MM-DD)")
        return None


def _decimal(row: dict, column: str, problems: list[str], where: str, default: str | None = None) -> Decimal | None:
    text = (row.get(column) or "").strip() or default
    if text is None:
        problems.append(f"{where}: {column} is empty")
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        problems.append(f"{where}: {column} {text!r} is not a number")
        return None


def parse_row(row: dict, where: str, problems: list[str]) -> Employee | None:
    """One CSV row as an Employee, or None with the reasons added to `problems`."""
    before = len(problems)
    emp_id = (row.get("id") or "").strip()
    if not emp_id:
        problems.append(f"{where}: id is empty")
    office = (row.get("office") or "").strip()
    if office not in OFFICES:
        problems.append(f"{where}: unknown office {office!r} (one of {', '.join(sorted(OFFICES))})")
    ctc = _decimal(row, "annual_ctc", problems, where)
    if ctc is not None and ctc <= 0:
        problems.append(f"{where}: annual_ctc must be positive")
    joined = _date(row, "join_date", problems, where)
    if joined is None and (row.get("join_date") or "").strip() == "":
        problems.append(f"{where}: join_date is empty")
    left = _date(row, "exit_date", problems, where)
    if joined and left and left < joined:
        problems.append(f"{where}: exit_date {left} is before join_date {joined}")
    tds = _decimal(row, "tds_rate", problems, where, default="0")
    if tds is not None and not 0 <= tds < 1:
        problems.append(f"{where}: tds_rate {tds} must be a share between 0 and 1 (0.12 for 12%)")
    leave_text = (row.get("unused_leave_days") or "").strip() or "0"
    if not leave_text.isdigit():
        problems.append(f"{where}: unused_leave_days {leave_text!r} must be a whole number of days")
    if len(problems) > before:
        return None
    return Employee(
        id=emp_id,
        name=row["name"].strip(),
        annual_ctc=ctc,
        join_date=joined,
        exit_date=left,
        office=office,
        tds_rate=tds,
        unused_leave_days=int(leave_text),
    )


def load(path: Path = SAMPLE) -> list[Employee]:
    """All employees in the file. Raises EmployeeDataError listing every problem, so a run never starts on a
    file that is half right."""
    problems: list[str] = []
    staff: list[Employee] = []
    seen: dict[str, int] = {}
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise EmployeeDataError(path, [f"header: missing column(s) {', '.join(missing)}"])
        for line, row in enumerate(reader, start=2):
            where = f"line {line} ({(row.get('id') or '?').strip()})"
            emp = parse_row(row, where, problems)
            if emp is None:
                continue
            if emp.id in seen:
                problems.append(f"{where}: duplicate id, first on line {seen[emp.id]}")
                continue
            seen[emp.id] = line
            staff.append(emp)
    if problems:
        raise EmployeeDataError(path, problems)
    return staff
