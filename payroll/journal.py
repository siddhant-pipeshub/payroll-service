"""The payroll journal: one balanced entry per office and month, for Accounting to import into the ledger.

Debits: salaries, bonuses, reimbursements and the employer's contributions (expense accounts).
Credits: what is owed to employees (net pay, paid by the bank transfer file), to the tax and social security
authorities, to the pension and provident funds, and the recoveries of what employees owed the company.

Every payslip line goes to exactly one account. A line code the journal doesn't know is an error, so a new kind
of line can't silently go missing from the books.
"""

import csv
import io
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from .config import settings
from .models import PayLine, Payslip
from .money import fmt, to_minor
from .period import Period

# Deductions and employer contributions, by line code (or code prefix, ending in "_").
LIABILITIES = {
    "PF": "provident_fund", "ER_EPS": "provident_fund", "ER_EPF": "provident_fund", "ER_EDLI": "provident_fund",
    "ER_PF_ADMIN": "provident_fund",
    "PT": "professional_tax",
    "LWF": "labour_welfare", "ER_LWF": "labour_welfare",
    "TDS": "income_tax", "TAX": "income_tax",
    "NI": "social_security", "ER_NI": "social_security",
    "CPP": "social_security", "CPP2": "social_security", "EI": "social_security",
    "ER_CPP": "social_security", "ER_EI": "social_security",
    "CPF": "social_security", "ER_CPF": "social_security", "ER_SDL": "social_security",
    "PENSION": "pension", "ER_PENSION": "pension",
    "ER_GRATUITY": "gratuity",
    "REC_": "employee_receivables",
}
EXPENSES = {"BONUS_": "bonuses", "REIMB_": "reimbursements"}  # every other earning is salary


@dataclass(frozen=True)
class Posting:
    account: str  # ledger account number
    name: str  # the account's key in config ("salaries")
    debit: Decimal
    credit: Decimal


def _lookup(code: str, table: dict[str, str]) -> str | None:
    if code in table:
        return table[code]
    return next((name for prefix, name in table.items() if prefix.endswith("_") and code.startswith(prefix)), None)


def account_for(line: PayLine) -> tuple[str, str]:
    """(debit or credit, account name) for one payslip or employer line."""
    if line.kind == "earning":
        return "debit", _lookup(line.code, EXPENSES) or "salaries"
    name = _lookup(line.code, LIABILITIES)
    if name is None:
        raise KeyError(f"no ledger account for payslip line {line.code} ({line.label})")
    return "credit", name


def postings(slips: list[Payslip]) -> list[Posting]:
    debit: dict[str, Decimal] = defaultdict(Decimal)
    credit: dict[str, Decimal] = defaultdict(Decimal)
    for s in slips:
        for line in s.lines:
            side, name = account_for(line)
            (debit if side == "debit" else credit)[name] += line.shown
        for line in s.employer:
            _, name = account_for(line)
            debit["employer_contributions"] += to_minor(line.amount)
            credit[name] += to_minor(line.amount)
        credit["net_pay"] += s.net_pay
    accounts = settings()["accounts"]
    out = [Posting(accounts[n], n, amount, Decimal(0)) for n, amount in sorted(debit.items(), key=lambda kv: accounts[kv[0]])]
    out += [Posting(accounts[n], n, Decimal(0), amount) for n, amount in sorted(credit.items(), key=lambda kv: accounts[kv[0]])]
    return [p for p in out if p.debit or p.credit]


def export(slips: list[Payslip], office: str, period: Period) -> str:
    """The entry as the CSV the ledger imports: one row per account."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["date", "entity", "account", "debit", "credit", "memo"])
    memo = f"Payroll {office} {period}"
    for p in postings(slips):
        w.writerow([period.pay_date.isoformat(), office, p.account, f"{p.debit:.2f}" if p.debit else "",
                    f"{p.credit:.2f}" if p.credit else "", f"{memo}: {p.name.replace('_', ' ')}"])
    return out.getvalue()


def render(slips: list[Payslip], currency: str) -> str:
    rows = [f"{'account':<8} {'':<24} {'debit':>16} {'credit':>16}"]
    for p in postings(slips):
        rows.append(f"{p.account:<8} {p.name.replace('_', ' '):<24} {fmt(p.debit, currency) if p.debit else '':>16} "
                    f"{fmt(p.credit, currency) if p.credit else '':>16}")
    return "\n".join(rows)
