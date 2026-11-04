"""Statutory rates and thresholds by year. Update these when HMRC (April) or the CRA (January) publish the
new year's figures; the payroll rules page in Confluence links the sources."""

from dataclasses import dataclass
from decimal import Decimal as D

from .period import Period


@dataclass(frozen=True)
class UkRates:
    """UK employee and employer National Insurance (Class 1) and workplace pension, monthly figures."""

    ni_primary_threshold: D  # employee NI starts above this
    ni_upper_earnings_limit: D  # main rate up to here, additional rate above
    ni_main_rate: D
    ni_additional_rate: D
    ni_secondary_threshold: D  # employer NI starts above this
    ni_employer_rate: D
    pension_lower: D  # qualifying earnings band for auto-enrolment
    pension_upper: D
    pension_employee_rate: D
    pension_employer_rate: D


# Keyed by the tax year's first calendar year: 2026 is 6 April 2026 to 5 April 2027.
UK = {
    2024: UkRates(D("1048"), D("4189"), D("0.08"), D("0.02"), D("758"), D("0.138"),
                  D("520"), D("4189"), D("0.05"), D("0.03")),
    2025: UkRates(D("1048"), D("4189"), D("0.08"), D("0.02"), D("417"), D("0.15"),
                  D("520"), D("4189"), D("0.05"), D("0.03")),
    2026: UkRates(D("1048"), D("4189"), D("0.08"), D("0.02"), D("417"), D("0.15"),
                  D("520"), D("4189"), D("0.05"), D("0.03")),
}


def uk(period: Period) -> UkRates:
    """The rates for the UK tax year the period's pay date falls in (salaries are paid at the end of the month,
    so April's pay is in the new tax year)."""
    year = period.year if period.month >= 4 else period.year - 1
    try:
        return UK[year]
    except KeyError:
        raise LookupError(f"no UK rates for the {year}/{(year + 1) % 100:02d} tax year in rates.py") from None
