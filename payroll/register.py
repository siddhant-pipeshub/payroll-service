"""The payroll register for one office: what Accounting books and reconciles with the bank transfer file."""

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
    cur = slips[0].currency if slips else "INR"
    rows = [f"{'id':<7} {'name':<22} {'earnings':>15} {'deductions':>15} {'net pay':>15}"]
    for s in slips:
        rows.append(f"{s.employee.id:<7} {s.employee.name:<22} {fmt(s.earnings, cur):>15} "
                    f"{fmt(s.deductions, cur):>15} {fmt(s.net_pay, cur):>15}")
    t = totals(slips)
    rows.append(f"{'TOTAL':<7} {len(slips):<22} {fmt(t['earnings'], cur):>15} {fmt(t['deductions'], cur):>15} "
                f"{fmt(t['net_pay'], cur):>15}")
    return "\n".join(rows)
