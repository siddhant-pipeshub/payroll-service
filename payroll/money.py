"""Money amounts are Decimals in rupees."""

from decimal import ROUND_HALF_UP, Decimal

PAISA = Decimal("0.01")


def to_paise(amount: Decimal) -> Decimal:
    """Round to whole paise, half up."""
    return amount.quantize(PAISA, rounding=ROUND_HALF_UP)


def fmt(amount: Decimal) -> str:
    return f"₹{amount:,.2f}"
