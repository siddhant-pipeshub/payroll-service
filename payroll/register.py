"""The payroll register: what Accounting books and reconciles with the bank transfer file."""

from decimal import Decimal

from .models import Payslip
from .money import fmt


def totals(slips: list[Payslip]) -> dict[str, Decimal]:
    return {
        "earnings": sum((s.earnings for s in slips), Decimal(0)),
        "deductions": sum((s.deductions for s in slips), Decimal(0)),
        "net_pay": sum((s.net_pay for s in slips), Decimal(0)),
    }


def render(slips: list[Payslip]) -> str:
    rows = [f"{'id':<7} {'name':<22} {'earnings':>14} {'deductions':>14} {'net pay':>14}"]
    for s in slips:
        rows.append(f"{s.employee.id:<7} {s.employee.name:<22} {fmt(s.earnings):>14} {fmt(s.deductions):>14} {fmt(s.net_pay):>14}")
    t = totals(slips)
    rows.append(f"{'TOTAL':<7} {len(slips):<22} {fmt(t['earnings']):>14} {fmt(t['deductions']):>14} {fmt(t['net_pay']):>14}")
    return "\n".join(rows)
