"""Payment files in each bank's upload format, one per office. Treasury uploads them; the summary file in
bankfile.py is what Accounting checks the payment's total against.

- BLR, HDFC Bank bulk upload: NEFT within India (RTGS from ₹2,00,000).
- LON, Barclays: Bacs bureau CSV (Bacs takes names and references of up to 18 characters, upper case).
- YYZ, RBC: EFT CSV for direct deposits.
- SIN, DBS: GIRO payroll (IDEAL bulk upload).

Employees with no bank details are not in the file; `build` returns them so Treasury can pay them by hand.
"""

import csv
import io
import re
from decimal import Decimal

from .models import Payslip
from .offices import OFFICES

RTGS_FROM = Decimal(200000)


def _bacs_text(text: str) -> str:
    """Bacs allows A-Z, 0-9, space and . & / - only, up to 18 characters."""
    return re.sub(r"[^A-Z0-9 .&/-]", "", text.upper())[:18]


def hdfc(slips: list[Payslip], office: str) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    debit = OFFICES[office].debit_account.split()[-1]
    for s in slips:
        mode = "R" if s.net_pay >= RTGS_FROM else "N"
        w.writerow([mode, s.employee.id, s.employee.bank_account, f"{s.net_pay:.2f}", s.employee.name[:40],
                    debit, f"SALARY {s.period}", s.period.pay_date.strftime("%d/%m/%Y"), s.employee.bank_code])
    return out.getvalue()


def bacs(slips: list[Payslip], office: str) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["sort_code", "account_number", "account_name", "amount", "reference", "payment_date"])
    for s in slips:
        w.writerow([s.employee.bank_code.replace("-", ""), s.employee.bank_account, _bacs_text(s.employee.name),
                    f"{s.net_pay:.2f}", _bacs_text(f"LUMENFOLD SAL {s.period.month:02d}"),
                    s.period.pay_date.isoformat()])
    return out.getvalue()


def rbc_eft(slips: list[Payslip], office: str) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["institution", "transit", "account", "payee", "amount", "due_date", "reference"])
    for s in slips:
        institution, transit = s.employee.bank_code.split("-")
        w.writerow([institution, transit, s.employee.bank_account, s.employee.name[:30], f"{s.net_pay:.2f}",
                    s.period.pay_date.isoformat(), f"PAYROLL {s.period}"])
    return out.getvalue()


def dbs_giro(slips: list[Payslip], office: str) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["PAYMENT_TYPE", "VALUE_DATE", "BANK_CODE", "ACCOUNT", "NAME", "AMOUNT", "PURPOSE", "REFERENCE"])
    for s in slips:
        w.writerow(["SAL", s.period.pay_date.strftime("%Y%m%d"), s.employee.bank_code, s.employee.bank_account,
                    s.employee.name[:35].upper(), f"{s.net_pay:.2f}", "SALA", f"SAL{s.period.year}{s.period.month:02d}"])
    return out.getvalue()


FORMATS = {"IN": hdfc, "GB": bacs, "CA": rbc_eft, "SG": dbs_giro}


def build(slips: list[Payslip], office: str) -> tuple[str, list[Payslip]]:
    """The office's payment file, and the payslips left out for missing bank details."""
    writer = FORMATS.get(OFFICES[office].country)
    if writer is None:
        raise LookupError(f"no payment file format for {office}")
    payable = [s for s in slips if s.employee.bank_code and s.employee.bank_account and s.net_pay > 0]
    missing = [s for s in slips if s not in payable and s.net_pay > 0]
    return writer(payable, office), missing
