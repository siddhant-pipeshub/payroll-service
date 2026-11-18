"""London: income tax at the declared rate (PAYE), employee National Insurance and the workplace pension.

The pension uses a net pay arrangement: the employee's contribution comes off pay before income tax. Employer
NI and the employer's pension contribution are not on the payslip; they are employer costs (`employer_lines`).
"""

from decimal import Decimal

from ..models import Employee
from ..period import Period
from ..rates import uk

ZERO = Decimal(0)


def _band(pay: Decimal, lower: Decimal, upper: Decimal | None = None) -> Decimal:
    """The part of `pay` between `lower` and `upper`."""
    top = pay if upper is None else min(pay, upper)
    return max(top - lower, ZERO)


def qualifying_earnings(pay: Decimal, period: Period) -> Decimal:
    r = uk(period)
    return _band(pay, r.pension_lower, r.pension_upper)


def employee_ni(pay: Decimal, period: Period) -> Decimal:
    r = uk(period)
    return (_band(pay, r.ni_primary_threshold, r.ni_upper_earnings_limit) * r.ni_main_rate
            + _band(pay, r.ni_upper_earnings_limit) * r.ni_additional_rate)


def lines(emp: Employee, period: Period, pay: Decimal, taxable_extra: Decimal = ZERO) -> tuple[list, list]:
    """`taxable_extra` (bonuses, taxable allowances) is earnings for tax, NI and the pension like salary."""
    earned = pay + taxable_extra
    pension = qualifying_earnings(earned, period) * uk(period).pension_employee_rate
    tax = (earned - pension) * emp.tds_rate
    earnings = [("BASE", "Base salary", pay)]
    deductions = [("TAX", "Income tax (PAYE)", tax), ("NI", "National Insurance", employee_ni(earned, period))]
    if pension:
        deductions.append(("PENSION", "Pension (net pay)", pension))
    return earnings, deductions


def employer_lines(emp: Employee, period: Period, earned: Decimal) -> list:
    r = uk(period)
    return [("ER_NI", "Employer National Insurance", _band(earned, r.ni_secondary_threshold) * r.ni_employer_rate),
            ("ER_PENSION", "Employer pension", qualifying_earnings(earned, period) * r.pension_employer_rate)]
