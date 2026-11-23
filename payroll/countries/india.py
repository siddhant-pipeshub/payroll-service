"""India: employer contributions. The salary structure and the employee's deductions are in payslip.py."""

from decimal import Decimal

from ..period import Period
from ..rates import INDIA, LABOUR_WELFARE


def pf_wages(employee_pf: Decimal) -> Decimal:
    """The wages PF was paid on this month (basic, including the basic share of any arrears)."""
    return employee_pf / INDIA.pf_rate


def employer_lines(employee_pf: Decimal) -> list[tuple[str, str, Decimal]]:
    wages = pf_wages(employee_pf)
    capped = min(wages, INDIA.pf_wage_ceiling)
    eps = capped * INDIA.eps_rate
    return [
        ("ER_EPS", "Employer pension scheme (EPS)", eps),
        ("ER_EPF", "Employer provident fund (EPF)", wages * INDIA.pf_rate - eps),
        ("ER_EDLI", "EDLI", capped * INDIA.edli_rate),
        ("ER_PF_ADMIN", "PF admin charges", wages * INDIA.pf_admin_rate),
        ("ER_GRATUITY", "Gratuity provision", wages * INDIA.gratuity_rate),
    ]


def labour_welfare(state: str, period: Period) -> tuple[Decimal, Decimal] | None:
    """(employee, employer) labour welfare fund contributions due this month in the state, if any."""
    lwf = LABOUR_WELFARE.get(state)
    if lwf is None or period.month not in lwf.months:
        return None
    return lwf.employee, lwf.employer
