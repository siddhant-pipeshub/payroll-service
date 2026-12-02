"""Statutory rates and thresholds by year. Update these when HMRC (April) or the CRA (January) publish the
new year's figures; the payroll rules page in Confluence links the sources."""

from dataclasses import dataclass
from decimal import Decimal as D

from .period import Period


@dataclass(frozen=True)
class IndiaRates:
    """Employer contributions in India (EPFO and gratuity). The employee's PF is in payslip.py."""

    pf_rate: D  # the employer matches the employee's 12%, split between EPS and EPF
    eps_rate: D  # pension scheme, on PF wages up to the ceiling
    pf_wage_ceiling: D
    edli_rate: D  # deposit-linked insurance, on PF wages up to the ceiling
    pf_admin_rate: D  # EPFO administration charges, on all PF wages
    gratuity_rate: D  # provision: 15/26 days of basic per year of service


INDIA = IndiaRates(D("0.12"), D("0.0833"), D("15000"), D("0.005"), D("0.005"), D("0.0481"))


@dataclass(frozen=True)
class LabourWelfare:
    """A state labour welfare fund: a fixed yearly (or half-yearly) contribution, deducted in set months."""

    employee: D
    employer: D
    months: tuple[int, ...]


# By state. Karnataka: once a year, with December salaries, due to the board by 15 January.
LABOUR_WELFARE = {"KA": LabourWelfare(D("50"), D("100"), (12,))}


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


@dataclass(frozen=True)
class CanadaRates:
    """Canada Pension Plan (CPP and the second additional contribution, CPP2) and Employment Insurance,
    annual figures. Employers match CPP and CPP2 and pay 1.4 times the employee's EI premium."""

    cpp_rate: D
    cpp_basic_exemption: D
    ympe: D  # year's maximum pensionable earnings
    cpp2_rate: D
    yampe: D  # year's additional maximum pensionable earnings
    ei_rate: D
    ei_max_insurable: D
    ei_employer_multiple: D = D("1.4")

    @property
    def cpp_max(self) -> D:
        return (self.ympe - self.cpp_basic_exemption) * self.cpp_rate

    @property
    def cpp2_max(self) -> D:
        return (self.yampe - self.ympe) * self.cpp2_rate

    @property
    def ei_max(self) -> D:
        return self.ei_max_insurable * self.ei_rate


# Keyed by calendar year (CPP and EI maximums reset in January).
CANADA = {
    2024: CanadaRates(D("0.0595"), D("3500"), D("68500"), D("0.04"), D("73200"), D("0.0166"), D("63200")),
    2025: CanadaRates(D("0.0595"), D("3500"), D("71300"), D("0.04"), D("81200"), D("0.0164"), D("65700")),
    2026: CanadaRates(D("0.0595"), D("3500"), D("74600"), D("0.04"), D("85000"), D("0.0163"), D("68900")),
}


def canada(period: Period) -> CanadaRates:
    try:
        return CANADA[period.year]
    except KeyError:
        raise LookupError(f"no Canadian CPP/EI rates for {period.year} in rates.py") from None


@dataclass(frozen=True)
class CpfBand:
    """CPF rates for one age band, for monthly wages above S$750."""

    above_age: int  # applies from the month after this birthday
    employer: D
    employee: D


@dataclass(frozen=True)
class SingaporeRates:
    ordinary_wage_ceiling: D  # monthly: CPF is due on ordinary wages up to here
    bands: tuple[CpfBand, ...]  # youngest first
    sdl_rate: D  # skills development levy (employer), on all wages, also for foreigners
    sdl_min: D
    sdl_max: D

    def band(self, age: int) -> CpfBand:
        return [b for b in self.bands if age >= b.above_age][-1]


# Keyed by calendar year. 2026: the ordinary wage ceiling goes to S$8,000 and the 55-65 rates go up.
SINGAPORE = {
    2026: SingaporeRates(
        D("8000"),
        (CpfBand(0, D("0.17"), D("0.20")), CpfBand(55, D("0.16"), D("0.18")), CpfBand(60, D("0.125"), D("0.125")),
         CpfBand(65, D("0.09"), D("0.075")), CpfBand(70, D("0.075"), D("0.05"))),
        D("0.0025"), D("2"), D("11.25"),
    ),
}


def singapore(period: Period) -> SingaporeRates:
    try:
        return SINGAPORE[period.year]
    except KeyError:
        raise LookupError(f"no Singapore CPF rates for {period.year} in rates.py") from None
