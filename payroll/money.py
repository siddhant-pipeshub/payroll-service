"""Money amounts are Decimals in the office's currency (INR, GBP, CAD, SGD).

Every payslip line is rounded half up to the minor unit when the line is built, with `to_minor`. Payslip
totals are the exact sums of those printed lines, so net pay is exactly gross earnings minus total deductions
and the register, the bank file and the journal all agree to the paisa (SRE-959). Never round a payslip total
on its own, and never feed payslip lines through `total`: that would round again and drift from the printed
figures (SRE-960).
"""

from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

MINOR_UNIT = Decimal("0.01")  # paisa, penny, cent

SYMBOLS = {"INR": "₹", "GBP": "£", "CAD": "CA$", "SGD": "S$"}


def to_minor(amount: Decimal) -> Decimal:
    """Round to the currency's minor unit, half up."""
    return amount.quantize(MINOR_UNIT, rounding=ROUND_HALF_UP)


def total(amounts: Iterable[Decimal]) -> Decimal:
    """Add up at full precision, then round once."""
    return to_minor(sum(amounts, Decimal(0)))


def fmt(amount: Decimal, currency: str = "INR") -> str:
    return f"{SYMBOLS.get(currency, currency + ' ')}{amount:,.2f}"
