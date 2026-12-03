"""Singapore: CPF for citizens and permanent residents, and the skills development levy.

There is no income tax withholding: employees file their own tax and the employer reports income on IR8A
(not in payroll-service yet). CPF follows the CPF Board's rules:

- Rates by age band; a new band applies from the month after the birthday that reaches it.
- Ordinary wages count up to the monthly ceiling.
- Total wages of S$50 or less: no CPF. Up to S$500: employer only. S$500 to S$750: the employee's share phases
  in at three times their rate on the wages above S$500.
- The total is rounded to the nearest dollar, the employee's share is rounded down to the dollar, and the
  employer pays the rest.
"""

from datetime import date
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from ..models import Employee
from ..period import Period
from ..rates import singapore

ZERO = Decimal(0)
CPF_RESIDENCIES = {"citizen", "pr"}  # shortcut: PRs in their first two years pay graduated rates; not supported, all PRs pay full rates.


def age_for(born: date, period: Period) -> int:
    """The age that sets the CPF band for `period`: completed years on the last day of the previous month."""
    day = period.previous().last
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day))


def _dollars(amount: Decimal, rounding: str) -> Decimal:
    return amount.quantize(Decimal(1), rounding=rounding)


def cpf(emp: Employee, period: Period, wages: Decimal) -> tuple[Decimal, Decimal]:
    """(employee, employer) CPF for the month's ordinary wages."""
    if emp.residency not in CPF_RESIDENCIES or wages <= 50:
        return ZERO, ZERO
    r = singapore(period)
    band = r.band(age_for(emp.date_of_birth, period))
    capped = min(wages, r.ordinary_wage_ceiling)
    employer = capped * band.employer
    if wages <= 500:
        employee = ZERO
    elif wages <= 750:
        employee = 3 * band.employee * (wages - 500)
    else:
        employee = capped * band.employee
    total = _dollars(employer + employee, ROUND_HALF_UP)
    employee = _dollars(employee, ROUND_DOWN)
    return employee, total - employee


def sdl(wages: Decimal, period: Period) -> Decimal:
    r = singapore(period)
    return min(max(wages * r.sdl_rate, r.sdl_min), r.sdl_max)


def lines(emp: Employee, period: Period, pay: Decimal, taxable_extra: Decimal = ZERO) -> tuple[list, list]:
    # shortcut: bonuses count as ordinary wages here; CPF treats them as additional wages with a yearly ceiling.
    # Fine for spot awards; upgrade before the first annual bonus in Singapore.
    employee, _ = cpf(emp, period, pay + taxable_extra)
    deductions = [("CPF", "CPF (employee)", employee)] if employee else []
    return [("BASE", "Base salary", pay)], deductions


def employer_lines(emp: Employee, period: Period, earned: Decimal) -> list:
    _, employer = cpf(emp, period, earned)
    return [("ER_CPF", "CPF (employer)", employer), ("ER_SDL", "Skills development levy", sdl(earned, period))]
