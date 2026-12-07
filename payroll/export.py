"""Payslips for the employee portal: JSON (the portal's import format, version 2) and a standalone HTML page
(the e-mailed copy). Amounts are strings with two decimals so nothing on the way turns them into floats.
"""

import html
import json
from pathlib import Path
from string import Template

from .models import Payslip
from .money import fmt
from .offices import OFFICES

FORMAT_VERSION = 2

PAGE = Template("""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Payslip $period $employee_id</title>
<style>
  body { font: 14px/1.4 system-ui, sans-serif; max-width: 40rem; margin: 2rem auto; color: #222; }
  table { width: 100%; border-collapse: collapse; }
  td { padding: .25rem 0; } td.amount { text-align: right; font-variant-numeric: tabular-nums; }
  tr.total td { border-top: 1px solid #999; font-weight: 600; }
  .muted { color: #666; }
</style>
</head>
<body>
<h1>Payslip for $month_name</h1>
<p>$name ($employee_id) &middot; Lumenfold, $city<br><span class="muted">Paid on $pay_date</span></p>
<h2>Earnings</h2>
<table>$earnings
<tr class="total"><td>Gross earnings</td><td class="amount">$gross</td></tr>
</table>
<h2>Deductions</h2>
<table>$deductions
<tr class="total"><td>Total deductions</td><td class="amount">$total_deductions</td></tr>
</table>
<h2>Net pay: $net_pay</h2>
<p class="muted">Questions about this payslip: people-ops@lumenfold.example.com</p>
</body>
</html>
""")


def to_dict(slip: Payslip) -> dict:
    emp, office = slip.employee, OFFICES[slip.employee.office]
    money = lambda amount: f"{amount:.2f}"  # noqa: E731
    return {
        "version": FORMAT_VERSION,
        "employee": {"id": emp.id, "name": emp.name, "office": emp.office},
        "period": str(slip.period),
        "pay_date": slip.period.pay_date.isoformat(),
        "currency": office.currency,
        "lines": [{"code": line.code, "label": line.label, "kind": line.kind, "amount": money(line.shown)}
                  for line in slip.lines],
        "employer_contributions": [{"code": line.code, "label": line.label, "amount": money(line.shown)}
                                   for line in slip.employer],
        "totals": {"earnings": money(slip.earnings), "deductions": money(slip.deductions),
                   "net_pay": money(slip.net_pay)},
    }


def to_json(slip: Payslip) -> str:
    return json.dumps(to_dict(slip), indent=2, ensure_ascii=False) + "\n"


def _rows(slip: Payslip, kind: str) -> str:
    cur = slip.currency
    return "".join(f'\n<tr><td>{html.escape(line.label)}</td><td class="amount">{html.escape(fmt(line.shown, cur))}</td></tr>'
                   for line in slip.lines if line.kind == kind)


def to_html(slip: Payslip) -> str:
    emp, cur = slip.employee, slip.currency
    return PAGE.substitute(
        period=slip.period, month_name=slip.period.first.strftime("%B %Y"), employee_id=html.escape(emp.id),
        name=html.escape(emp.name), city=html.escape(OFFICES[emp.office].city),
        pay_date=slip.period.pay_date.strftime("%d %B %Y"), earnings=_rows(slip, "earning"),
        deductions=_rows(slip, "deduction"), gross=html.escape(fmt(slip.earnings, cur)),
        total_deductions=html.escape(fmt(slip.deductions, cur)), net_pay=html.escape(fmt(slip.net_pay, cur)),
    )


WRITERS = {"json": to_json, "html": to_html}


def write_all(slips: list[Payslip], directory: Path, kind: str) -> list[Path]:
    """One file per payslip, named <employee id>-<YYYY-MM>.<kind>."""
    directory.mkdir(parents=True, exist_ok=True)
    out = []
    for slip in slips:
        path = directory / f"{slip.employee.id}-{slip.period}.{kind}"
        if path.resolve().parent != directory.resolve():
            raise ValueError(f"employee id {slip.employee.id!r} would write outside {directory}")
        path.write_text(WRITERS[kind](slip), encoding="utf-8")
        out.append(path)
    return out
