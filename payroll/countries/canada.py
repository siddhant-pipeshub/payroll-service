"""Toronto: income tax at the declared rate, CPP, CPP2 and EI.

CPP and EI stop for the year once the employee has paid the annual maximum, and CPP2 is due only on the
earnings between the two pensionable maximums, so this month's contributions depend on the year to date. The
year to date is worked out again from January (or the joining month) with the same rules, so there is no
stored state to get out of step.
"""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from ..models import Employee
from ..money import to_minor
from ..period import Period
from ..rates import canada

ZERO = Decimal(0)


@dataclass
class Contributions:
    cpp: Decimal = ZERO
    cpp2: Decimal = ZERO
    ei: Decimal = ZERO
    earnings: Decimal = ZERO  # pensionable and insurable earnings (the same thing for a salary)

    def add(self, other: "Contributions") -> None:
        self.cpp += other.cpp
        self.cpp2 += other.cpp2
        self.ei += other.ei
        self.earnings += other.earnings


def _clamp(amount: Decimal, low: Decimal, high: Decimal) -> Decimal:
    return min(max(amount, low), high)


def month(pay: Decimal, ytd: Contributions, period: Period) -> Contributions:
    """This month's contributions, given what was paid earlier in the year. Contributions are what is actually
    deducted, to the cent, so the year's total never passes the maximum because of rounding."""
    r = canada(period)
    cpp = _clamp(to_minor((pay - r.cpp_basic_exemption / 12) * r.cpp_rate), ZERO, to_minor(r.cpp_max) - ytd.cpp)
    above = lambda earned: _clamp(earned - r.ympe, ZERO, r.yampe - r.ympe)  # noqa: E731
    cpp2 = _clamp(to_minor((above(ytd.earnings + pay) - above(ytd.earnings)) * r.cpp2_rate), ZERO,
                  r.cpp2_max - ytd.cpp2)
    ei = _clamp(to_minor(pay * r.ei_rate), ZERO, to_minor(r.ei_max) - ytd.ei)
    return Contributions(cpp, cpp2, ei, pay)


def year_to_date(emp: Employee, period: Period, pay_for: Callable[[Period], Decimal]) -> Contributions:
    """Contributions from January up to, not including, `period`."""
    ytd = Contributions()
    for p in period.months_since(Period(period.year, 1)):
        if emp.active_in(p):
            ytd.add(month(pay_for(p), ytd, p))
    return ytd


def lines(emp: Employee, period: Period, pay: Decimal, pay_for: Callable[[Period], Decimal],
          taxable_extra: Decimal = ZERO) -> tuple[list, list]:
    """`taxable_extra` (bonuses, taxable allowances) is pensionable and insurable like salary."""
    # shortcut: the year to date counts salary only, not bonuses paid in earlier months; fine while bonuses are
    # small next to the maximums, upgrade when payslips are archived and the year to date can be read back.
    earned = pay + taxable_extra
    c = month(earned, year_to_date(emp, period, pay_for), period)
    earnings = [("BASE", "Base salary", pay)]
    deductions = [("TAX", "Income tax withheld", earned * emp.tds_rate)]
    for code, label, amount in (("CPP", "Canada Pension Plan", c.cpp), ("CPP2", "CPP2", c.cpp2),
                                ("EI", "Employment Insurance", c.ei)):
        if amount:  # nothing once the year's maximum is reached
            deductions.append((code, label, amount))
    return earnings, deductions


def employer_lines(emp: Employee, period: Period, earned: Decimal, pay_for: Callable[[Period], Decimal]) -> list:
    c = month(earned, year_to_date(emp, period, pay_for), period)
    return [("ER_CPP", "Employer CPP and CPP2", c.cpp + c.cpp2),
            ("ER_EI", "Employer EI", c.ei * canada(period).ei_employer_multiple)]
