"""Money amounts are Decimals in the office's currency (INR, GBP, CAD)."""

from decimal import ROUND_HALF_UP, Decimal

MINOR_UNIT = Decimal("0.01")  # paisa, penny, cent

SYMBOLS = {"INR": "₹", "GBP": "£", "CAD": "CA$"}


def to_minor(amount: Decimal) -> Decimal:
    """Round to the currency's minor unit, half up."""
    return amount.quantize(MINOR_UNIT, rounding=ROUND_HALF_UP)


def fmt(amount: Decimal, currency: str = "INR") -> str:
    return f"{SYMBOLS.get(currency, currency + ' ')}{amount:,.2f}"
