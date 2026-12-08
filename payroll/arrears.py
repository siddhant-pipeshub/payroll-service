"""Arrears: salary for earlier months, paid with this month's payroll.

- Salary revisions with retrospective effect. A revision approved after the lock day, or effective from a past
  month, is first paid in `Revision.paid_from`; that payroll also pays the difference for every month since
  `effective_from`, each month worked out as it was paid (joining and leaving months pro-rated the same way).
- Joiners after the lock day. Someone who joins after the month's payroll is locked is not in that month's run;
  the next month pays their joining month as arrears. Their inputs for the joining month go in the next month's
  file too (inputs.py rejects them in the joining month).
"""

from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal

from .config import lock_day
from .models import Employee
from .period import Period

PayFor = Callable[[Employee, Period], Decimal]  # payslip.monthly_pay


def joined_after_lock(emp: Employee, period: Period) -> bool:
    """Joined after the month's lock day and still employed at the end of it, so the joining month is paid with
    the next month's payroll. Someone who also leaves that month is paid in the month itself (there is no next
    payroll for them)."""
    return (period.contains(emp.join_date) and emp.join_date > period.lock_date(lock_day())
            and (emp.exit_date is None or emp.exit_date > period.last))


def in_payroll(emp: Employee, period: Period) -> bool:
    """Whether the employee is in this month's run: employed, and not a joiner after the lock day."""
    return emp.active_in(period) and not joined_after_lock(emp, period)


def revision_arrears(emp: Employee, period: Period, pay_for: PayFor) -> list[tuple[Period, Decimal]]:
    """(month, difference) for each month a revision first paid in `period` was owed but not paid."""
    out = []
    for r in emp.revisions:
        if r.paid_from != period:
            continue
        before = replace(emp, annual_ctc=r.previous_ctc, revisions=())
        after = replace(emp, annual_ctc=r.annual_ctc, revisions=())
        for month in period.months_since(Period.of(r.effective_from)):
            if emp.active_in(month):
                out.append((month, pay_for(after, month) - pay_for(before, month)))
    return out


def lines(emp: Employee, period: Period, pay_for: PayFor) -> list[tuple[str, str, Decimal]]:
    """Arrears earnings lines for the payslip of `period`."""
    out = []
    previous = period.previous()
    if joined_after_lock(emp, previous):
        out.append(("JOIN_ARR", f"Salary for {previous} (joined after lock)", pay_for(emp, previous)))
    revision = revision_arrears(emp, period, pay_for)
    if revision:
        first, last = revision[0][0], revision[-1][0]
        months = str(first) if first == last else f"{first} to {last}"
        out.append(("REV_ARR", f"Revision arrears {months}", sum((d for _, d in revision), Decimal(0))))
    return out
