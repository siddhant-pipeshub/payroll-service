"""The variance report: what changed in an office's payroll since last month, for People Ops to review before
the lock day. Every joiner, leaver, salary change and one-off line is listed with the reason, and so is any net
pay that moved by more than the threshold without one.
"""

from dataclasses import dataclass, field
from decimal import Decimal

from .models import Payslip
from .money import fmt

# Lines on every payslip (or every year, like the labour welfare fund): not worth a reason of their own.
ROUTINE = {"BASIC", "HRA", "SPECIAL", "BASE", "PF", "PT", "LWF", "TDS", "TAX", "NI", "PENSION", "CPP", "CPP2", "EI"}


@dataclass
class Change:
    employee_id: str
    name: str
    previous: Decimal | None  # last month's net pay (None: not paid last month)
    current: Decimal | None
    reasons: list[str] = field(default_factory=list)

    @property
    def difference(self) -> Decimal:
        return (self.current or Decimal(0)) - (self.previous or Decimal(0))

    @property
    def percent(self) -> Decimal | None:
        if not self.previous:
            return None
        return (self.difference / self.previous * 100).quantize(Decimal("0.1"))


@dataclass
class Summary:
    headcount: int
    earnings: Decimal
    net_pay: Decimal
    total_cost: Decimal  # gross earnings plus the employer's contributions

    @classmethod
    def of(cls, slips: list[Payslip]) -> "Summary":
        return cls(len(slips), sum((s.earnings for s in slips), Decimal(0)), sum((s.net_pay for s in slips), Decimal(0)),
                   sum((s.earnings + sum((e.shown for e in s.employer), Decimal(0)) for s in slips), Decimal(0)))


def _one_off(slip: Payslip) -> set[str]:
    return {line.code for line in slip.lines if line.code not in ROUTINE}


def reasons(prev: Payslip | None, cur: Payslip | None) -> list[str]:
    if prev is None:
        joined = "joined" if cur.employee.join_date >= cur.period.previous().first else "back on payroll"
        return [joined] + [f"+{code}" for code in sorted(_one_off(cur))]
    if cur is None:
        return ["left" if prev.employee.exit_date else "not on payroll"]
    out = []
    old_ctc, new_ctc = prev.employee.ctc_paid_in(prev.period), cur.employee.ctc_paid_in(cur.period)
    if old_ctc != new_ctc:
        out.append(f"CTC {old_ctc:,} -> {new_ctc:,}")
    if cur.employee.exit_date and cur.period.contains(cur.employee.exit_date):
        out.append(f"leaving {cur.employee.exit_date}")
    if prev.employee.join_date >= prev.period.first:
        out.append("first full month")
    added, removed = _one_off(cur) - _one_off(prev), _one_off(prev) - _one_off(cur)
    out += [f"+{code}" for code in sorted(added)] + [f"-{code}" for code in sorted(removed)]
    return out


def compare(previous: list[Payslip], current: list[Payslip], threshold: Decimal = Decimal(5)) -> list[Change]:
    """Changes from last month's slips to this month's, by employee id. An employee with no reason and a net pay
    change within `threshold` percent is left out."""
    prev = {s.employee.id: s for s in previous}
    cur = {s.employee.id: s for s in current}
    out = []
    for emp_id in sorted(prev.keys() | cur.keys()):
        p, c = prev.get(emp_id), cur.get(emp_id)
        change = Change(emp_id, (c or p).employee.name, p.net_pay if p else None, c.net_pay if c else None, reasons(p, c))
        if not change.reasons and change.percent is not None and abs(change.percent) > threshold:
            change.reasons.append("no reason found: check")
        if change.reasons:
            out.append(change)
    return out


def render(previous: list[Payslip], current: list[Payslip], currency: str, threshold: Decimal = Decimal(5)) -> str:
    before, after = Summary.of(previous), Summary.of(current)
    money = lambda v: fmt(v, currency) if v is not None else "-"  # noqa: E731
    rows = [f"{'':<18} {'last month':>16} {'this month':>16}",
            f"{'headcount':<18} {before.headcount:>16} {after.headcount:>16}",
            f"{'gross earnings':<18} {money(before.earnings):>16} {money(after.earnings):>16}",
            f"{'net pay':<18} {money(before.net_pay):>16} {money(after.net_pay):>16}",
            f"{'total cost':<18} {money(before.total_cost):>16} {money(after.total_cost):>16}",
            "",
            f"{'id':<7} {'name':<22} {'last month':>14} {'this month':>14} {'change':>8}  reasons"]
    for c in compare(previous, current, threshold):
        pct = f"{c.percent:+}%" if c.percent is not None else "new"
        rows.append(f"{c.employee_id:<7} {c.name:<22} {money(c.previous):>14} {money(c.current):>14} {pct:>8}  "
                    + ", ".join(c.reasons))
    return "\n".join(rows)
