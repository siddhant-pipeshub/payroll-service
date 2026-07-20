"""The offices whose payroll runs here. US payroll (San Francisco, New York) runs on the payroll provider."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Office:
    code: str
    city: str
    currency: str
    india: bool = False  # Indian salary structure: basic, HRA, special allowance, PF, professional tax, TDS


OFFICES = {
    o.code: o
    for o in (
        Office("BLR", "Bengaluru", "INR", india=True),
        Office("LON", "London", "GBP"),
        Office("YYZ", "Toronto", "CAD"),
    )
}
