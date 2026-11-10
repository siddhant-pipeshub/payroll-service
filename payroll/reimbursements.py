"""Expense reimbursements paid with salary: what each office reimburses, the monthly cap, and whether it is
taxed. Claims are approved in the expense tool; payroll only pays them, up to the cap.

Caps are per employee per month. A claim above the cap is paid up to the cap and the rest is rejected (the
employee re-claims it through the expense tool if it was a business expense).
"""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Category:
    label: str
    monthly_cap: Decimal
    taxable: bool = False  # most reimbursements are business expenses against receipts, so not income


POLICY: dict[str, dict[str, Category]] = {
    "BLR": {
        "INTERNET": Category("Internet reimbursement", Decimal(1500)),
        "PHONE": Category("Mobile phone reimbursement", Decimal(1000)),
        "BOOKS": Category("Books and periodicals", Decimal(2000)),
        "LEARNING": Category("Learning allowance", Decimal(5000), taxable=True),
    },
    "LON": {
        # HMRC: up to £6 a week for working from home, tax free without receipts
        "HOMEWORKING": Category("Homeworking allowance", Decimal(26)),
        "EYECARE": Category("Eye test (DSE)", Decimal(40)),
        "LEARNING": Category("Learning allowance", Decimal(150), taxable=True),
    },
    "YYZ": {
        "INTERNET": Category("Internet reimbursement", Decimal(75)),
        "PHONE": Category("Mobile phone reimbursement", Decimal(60)),
        "LEARNING": Category("Learning allowance", Decimal(150), taxable=True),
    },
}


@dataclass(frozen=True)
class Approved:
    code: str
    category: Category
    claimed: Decimal
    paid: Decimal

    @property
    def rejected(self) -> Decimal:
        return self.claimed - self.paid


def categories(office: str) -> dict[str, Category]:
    return POLICY.get(office, {})


def approve(office: str, claims: list[tuple[str, Decimal]]) -> list[Approved]:
    """One line per category: the month's claims in it added up, then capped."""
    policy = categories(office)
    by_code: dict[str, Decimal] = {}
    for code, amount in claims:
        if code not in policy:
            raise KeyError(f"{office} has no reimbursement category {code}")
        by_code[code] = by_code.get(code, Decimal(0)) + amount
    return [Approved(code, policy[code], claimed, min(claimed, policy[code].monthly_cap))
            for code, claimed in sorted(by_code.items())]
