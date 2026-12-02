"""Money amounts are Decimals in the office's currency (INR, GBP, CAD, SGD).

Amounts stay at full precision through a calculation and are rounded once, at the end, with `total` or
`to_minor`. Rounding intermediate values throws away precision, and the error builds up across lines and
employees (SRE-960).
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
