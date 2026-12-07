"""Read employees from a CSV file (data/sample_employees.csv has the columns) and check them before a run."""

import csv
import re
from dataclasses import replace
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .models import Employee, Revision
from .offices import OFFICES
from .period import Period

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample_employees.csv"
SAMPLE_REVISIONS = SAMPLE.with_name("sample_revisions.csv")

REQUIRED = ("id", "name", "office", "annual_ctc", "join_date", "exit_date", "tds_rate")

# Bank details by country: (bank code, account number). Empty is allowed (not paid until they are filled in).
BANK_FORMATS = {
    "IN": (re.compile(r"[A-Z]{4}0[A-Z0-9]{6}"), re.compile(r"\d{9,18}")),  # IFSC
    "GB": (re.compile(r"\d{2}-\d{2}-\d{2}"), re.compile(r"\d{8}")),  # sort code
    "CA": (re.compile(r"\d{3}-\d{5}"), re.compile(r"\d{7,12}")),  # institution-transit
    "SG": (re.compile(r"\d{4}"), re.compile(r"\d{9,12}")),  # bank code
}
# Singapore: a permanent resident's year sets the CPF rates. pr3 is the third year onwards (full rates); pr1 and
# pr2 pay graduated rates, which are not supported yet. A bare "pr" is rejected: it doesn't say which.
RESIDENCIES = {"citizen", "pr1", "pr2", "pr3", "foreigner"}
ID = re.compile(r"[A-Za-z0-9_-]+")  # ids name exported files, so nothing that reads as a path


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
    elif not ID.fullmatch(emp_id):
        problems.append(f"{where}: id {emp_id!r} may only have letters, digits, - and _")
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
    uan = (row.get("uan") or "").strip()
    if uan and not (uan.isdigit() and len(uan) == 12):
        problems.append(f"{where}: uan {uan!r} must be 12 digits")
    if uan and office in OFFICES and not OFFICES[office].india:
        problems.append(f"{where}: uan is for India; {office} has no provident fund")
    bank_code, account = (row.get("bank_code") or "").strip(), (row.get("bank_account") or "").strip()
    formats = BANK_FORMATS.get(OFFICES[office].country) if office in OFFICES else None
    if (bank_code or account) and formats:
        if not formats[0].fullmatch(bank_code):
            problems.append(f"{where}: bank_code {bank_code!r} is not a valid {OFFICES[office].country} bank code")
        if not formats[1].fullmatch(account):
            problems.append(f"{where}: bank_account {account!r} is not a valid account number")
    born = _date(row, "date_of_birth", problems, where)
    residency = (row.get("residency") or "").strip().lower()
    if office in OFFICES and OFFICES[office].country == "SG":
        if residency not in RESIDENCIES:
            problems.append(f"{where}: residency must be one of {', '.join(sorted(RESIDENCIES))} in {office}")
        elif residency in ("pr1", "pr2"):
            problems.append(f"{where}: graduated CPF rates for first- and second-year PRs are not supported yet")
        elif residency != "foreigner" and born is None:
            problems.append(f"{where}: date_of_birth is needed for CPF")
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
        uan=uan,
        bank_code=bank_code,
        bank_account=account,
        date_of_birth=born,
        residency=residency,
    )


def load_revisions(path: Path, staff: dict[str, Employee], problems: list[str]) -> dict[str, list[Revision]]:
    """Salary revisions by employee, oldest first. The latest one must end at the employee file's CTC."""
    out: dict[str, list[Revision]] = {}
    with open(path, newline="") as f:
        for line, row in enumerate(csv.DictReader(f), start=2):
            where = f"{path.name} line {line} ({row.get('employee_id') or '?'})"
            before = len(problems)
            emp = staff.get(row.get("employee_id", ""))
            if emp is None:
                problems.append(f"{where}: unknown employee")
            start = _date(row, "effective_from", problems, where)
            if start is not None and start.day != 1:
                problems.append(f"{where}: effective_from must be the 1st of a month")
            old = _decimal(row, "previous_ctc", problems, where)
            new = _decimal(row, "annual_ctc", problems, where)
            try:
                paid_from = Period.parse(row.get("paid_from", ""))
            except ValueError:
                problems.append(f"{where}: paid_from {row.get('paid_from')!r} is not a month (YYYY-MM)")
                paid_from = None
            if start and paid_from and paid_from < Period.of(start):
                problems.append(f"{where}: paid_from {paid_from} is before the revision takes effect")
            if len(problems) == before:
                out.setdefault(emp.id, []).append(Revision(start, old, new, paid_from))
    for emp_id, revisions in out.items():
        revisions.sort(key=lambda r: r.effective_from)
        # Employee.ctc_paid_in relies on this order: a later revision is never paid before an earlier one.
        for earlier, later in zip(revisions, revisions[1:]):
            if later.paid_from < earlier.paid_from:
                problems.append(f"{path.name}: {emp_id}'s revision from {later.effective_from} is paid from "
                                f"{later.paid_from}, before the one from {earlier.effective_from} ({earlier.paid_from})")
        left = staff[emp_id].exit_date
        for r in revisions:
            if left and r.paid_from > Period.of(left):
                problems.append(f"{path.name}: {emp_id}'s revision from {r.effective_from} is paid from {r.paid_from}, "
                                f"after the leaving month: pay it with the final settlement at the latest")
        if revisions[-1].annual_ctc != staff[emp_id].annual_ctc:
            problems.append(f"{path.name}: {emp_id}'s latest revision ({revisions[-1].annual_ctc}) is not the CTC "
                            f"in the employee file ({staff[emp_id].annual_ctc})")
    return out


def load(path: Path = SAMPLE, revisions: Path | None = None) -> list[Employee]:
    """All employees in the file, with their salary revisions (`revisions`; for the sample employee file,
    data/sample_revisions.csv). Raises EmployeeDataError listing every problem, so a run never starts on a
    file that is half right."""
    if revisions is None and path == SAMPLE:
        revisions = SAMPLE_REVISIONS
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
    if revisions is not None:
        by_id = load_revisions(revisions, {e.id: e for e in staff}, problems)
        staff = [replace(e, revisions=tuple(by_id.get(e.id, ()))) for e in staff]
    if problems:
        raise EmployeeDataError(path, problems)
    return staff
