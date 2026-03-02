"""The bank transfer file (bulk NEFT upload): one row per payslip, then the total."""

import csv
import io
from decimal import Decimal

from .models import Payslip


def bank_file(slips: list[Payslip]) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["employee_id", "name", "amount"])
    for s in slips:
        w.writerow([s.employee.id, s.employee.name, f"{s.net_pay:.2f}"])
    w.writerow(["TOTAL", len(slips), f"{sum((s.net_pay for s in slips), Decimal(0)):.2f}"])
    return out.getvalue()
