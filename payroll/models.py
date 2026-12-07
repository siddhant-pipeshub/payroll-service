from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .money import to_minor, total
from .period import Period


@dataclass(frozen=True)
class Revision:
    """A new annual CTC from `effective_from` (the 1st of a month), first paid in the payroll of `paid_from`.
    The months in between are paid as arrears in `paid_from` (arrears.py)."""

    effective_from: date
    previous_ctc: Decimal
    annual_ctc: Decimal
    paid_from: Period


@dataclass(frozen=True)
class Employee:
    id: str
    name: str
    annual_ctc: Decimal
    join_date: date
    exit_date: date | None = None
    office: str = "BLR"
    tds_rate: Decimal = Decimal(0)  # income tax withheld, as a share of taxable pay (from the employee's declaration)
    unused_leave_days: int = 0  # earned leave left on the last day, paid out in the final settlement
    revisions: tuple[Revision, ...] = ()  # oldest first; annual_ctc is the CTC after the latest one
    uan: str = ""  # EPFO universal account number (India); new joiners may not have one yet
    bank_code: str = ""  # IFSC (India), sort code (UK) or institution-transit (Canada)
    bank_account: str = ""
    date_of_birth: date | None = None  # needed where contributions depend on age (CPF in Singapore)
    residency: str = ""  # Singapore: "citizen", "pr1", "pr2", "pr3" (year as a PR) or "foreigner" (no CPF)

    def active_in(self, period: Period) -> bool:
        return self.join_date <= period.last and (self.exit_date is None or self.exit_date >= period.first)

    def ctc_paid_in(self, period: Period) -> Decimal:
        """The annual CTC that the payroll of `period` pays: a revision counts from the month it is first paid."""
        for r in self.revisions:
            if period < r.paid_from:
                return r.previous_ctc
        return self.annual_ctc


@dataclass(frozen=True)
class PayLine:
    code: str
    label: str
    kind: str  # "earning" or "deduction" ("employer" for Payslip.employer)
    amount: Decimal  # full precision

    @property
    def shown(self) -> Decimal:
        """The amount printed on the payslip."""
        return to_minor(self.amount)


@dataclass(frozen=True)
class Payslip:
    employee: Employee
    period: Period
    lines: tuple[PayLine, ...]
    employer: tuple[PayLine, ...] = ()  # employer contributions (kind "employer"): a cost, not on the payslip totals

    @property
    def currency(self) -> str:
        from .offices import OFFICES

        return OFFICES[self.employee.office].currency

    @property
    def earnings(self) -> Decimal:
        return total(line.amount for line in self.lines if line.kind == "earning")

    @property
    def deductions(self) -> Decimal:
        return total(line.amount for line in self.lines if line.kind == "deduction")

    @property
    def net_pay(self) -> Decimal:
        return total(line.amount if line.kind == "earning" else -line.amount for line in self.lines)
