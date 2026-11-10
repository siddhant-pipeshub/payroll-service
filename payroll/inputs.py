"""Monthly inputs: one-off amounts People Ops sends for a month's payroll, as a CSV file per month
(data/inputs/YYYY-MM.csv in the sample).

    employee_id,type,code,amount,note
    E1003,BONUS,REFERRAL,25000,referral: Nisha Bhat
    E1003,REIMB,INTERNET,1499,October bill

Types: BONUS (taxable earnings), REIMB (expense reimbursements, see reimbursements.py) and RECOVERY
(deductions). Inputs close on the lock day; later ones go into the next month's file.
"""

import csv
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

from . import reimbursements
from .models import Employee
from .period import Period

DIR = Path(__file__).resolve().parent.parent / "data" / "inputs"

BONUSES = {
    "JOINING": "Joining bonus",
    "REFERRAL": "Referral bonus",
    "SPOT": "Spot award",
    "RETENTION": "Retention bonus",
}

# code: (label, reduces taxable pay). Recovering an overpayment in the same tax year gives back the tax on it;
# an advance was never taxed, so recovering it changes nothing.
RECOVERIES = {
    "OVERPAY": ("Salary overpayment recovery", True),
    "ADVANCE": ("Salary advance recovery", False),
    "NOTICE": ("Notice period shortfall", True),
    "ASSET": ("Unreturned equipment", False),
}

ZERO = Decimal(0)


class InputsError(ValueError):
    pass


@dataclass(frozen=True)
class Input:
    employee_id: str
    type: str
    code: str
    amount: Decimal
    note: str = ""


@dataclass
class Adjustments:
    """One employee's inputs for the month, as payslip lines."""

    earnings: list = field(default_factory=list)  # (code, label, amount)
    deductions: list = field(default_factory=list)
    taxable: Decimal = ZERO  # what the inputs add to taxable pay (negative for an overpayment recovered)
    rejected: list = field(default_factory=list)  # messages for the variance report and the run log


NONE = Adjustments()


@dataclass
class Inputs:
    period: Period
    rows: list[Input]

    def for_employee(self, emp: Employee) -> Adjustments:
        mine = [r for r in self.rows if r.employee_id == emp.id]
        if not mine:
            return NONE
        adj = Adjustments()
        for r in mine:
            if r.type == "BONUS":
                adj.earnings.append((f"BONUS_{r.code}", BONUSES[r.code], r.amount))
                adj.taxable += r.amount
            elif r.type == "RECOVERY":
                label, reduces_taxable = RECOVERIES[r.code]
                adj.deductions.append((f"REC_{r.code}", label, r.amount))
                if reduces_taxable:
                    adj.taxable -= r.amount
        claims = [(r.code, r.amount) for r in mine if r.type == "REIMB"]
        for a in reimbursements.approve(emp.office, claims):
            if a.paid:
                adj.earnings.append((f"REIMB_{a.code}", a.category.label, a.paid))
                if a.category.taxable:
                    adj.taxable += a.paid
            if a.rejected:
                adj.rejected.append(f"{emp.id}: {a.category.label} claimed {a.claimed}, paid {a.paid} "
                                    f"(monthly cap {a.category.monthly_cap})")
        return adj


def path_for(period: Period, directory: Path = DIR) -> Path:
    return directory / f"{period}.csv"


def _check(row: dict, line: int, staff: dict[str, Employee]) -> list[str]:
    where = f"line {line}"
    problems = []
    emp = staff.get(row.get("employee_id", ""))
    if emp is None:
        problems.append(f"{where}: unknown employee {row.get('employee_id')!r}")
    kind, code = row.get("type", ""), row.get("code", "")
    known = {"BONUS": BONUSES, "RECOVERY": RECOVERIES,
             "REIMB": reimbursements.categories(emp.office) if emp else {}}.get(kind)
    if known is None:
        problems.append(f"{where}: unknown type {kind!r} (BONUS, REIMB or RECOVERY)")
    elif emp and code not in known:
        problems.append(f"{where}: unknown {kind} code {code!r} for {emp.office} ({', '.join(sorted(known))})")
    try:
        if Decimal(row.get("amount", "")) <= 0:
            problems.append(f"{where}: amount must be positive")
    except InvalidOperation:
        problems.append(f"{where}: amount {row.get('amount')!r} is not a number")
    return problems


def load(path: Path, period: Period, staff: list[Employee]) -> Inputs:
    """The month's inputs, checked against the employee file. A missing file means no inputs this month."""
    if not path.exists():
        return Inputs(period, [])
    by_id = {e.id: e for e in staff}
    rows, problems = [], []
    with open(path, newline="") as f:
        for line, row in enumerate(csv.DictReader(f), start=2):
            row = {k: (v or "").strip() for k, v in row.items()}
            found = _check(row, line, by_id)
            if found:
                problems += found
                continue
            emp = by_id[row["employee_id"]]
            if not emp.active_in(period):
                problems.append(f"line {line}: {emp.id} is not employed in {period}")
                continue
            rows.append(Input(row["employee_id"], row["type"], row["code"], Decimal(row["amount"]), row.get("note", "")))
    if problems:
        raise InputsError(f"{path}:\n" + "\n".join(f"  {p}" for p in problems))
    return Inputs(period, rows)
