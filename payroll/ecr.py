"""The EPFO electronic challan cum return (ECR): the monthly provident fund return for the Indian office,
uploaded on the EPFO employer portal by the 15th of the next month.

One line per member, fields separated by #~#, amounts in whole rupees (EPFO rounds to the nearest rupee):

    UAN#~#NAME#~#GROSS WAGES#~#EPF WAGES#~#EPS WAGES#~#EDLI WAGES#~#EPF CONTRI#~#EPS CONTRI#~#EPF EPS DIFF#~#NCP DAYS#~#REFUNDS

EPF contribution is the employee's 12%; EPS is the employer's 8.33% on wages up to the ceiling; the difference
is the employer's share to EPF. NCP (non-contributory) days are the days of the month the member was not on the
rolls: before joining or after leaving.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from .countries import india
from .models import Payslip
from .rates import INDIA

SEP = "#~#"


def rupees(amount: Decimal) -> int:
    return int(amount.quantize(Decimal(1), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Member:
    uan: str
    name: str
    gross: int
    epf_wages: int
    eps_wages: int
    edli_wages: int
    epf: int
    eps: int
    diff: int
    ncp_days: int

    def line(self) -> str:
        fields = [self.uan, self.name.upper(), self.gross, self.epf_wages, self.eps_wages, self.edli_wages, self.epf,
                  self.eps, self.diff, self.ncp_days, 0]
        return SEP.join(str(f) for f in fields)


def ncp_days(slip: Payslip) -> int:
    emp, period = slip.employee, slip.period
    first = max(emp.join_date, period.first)
    last = min(emp.exit_date or period.last, period.last)
    return period.days - ((last - first).days + 1)


def member(slip: Payslip) -> Member | None:
    """The slip's ECR line, or None when there is no PF on it."""
    pf = next((line.amount for line in slip.lines if line.code == "PF"), None)
    if not pf:
        return None
    wages = india.pf_wages(pf)
    capped = min(wages, INDIA.pf_wage_ceiling)
    gross = sum((line.shown for line in slip.lines if line.kind == "earning" and not line.code.startswith("REIMB_")),
                Decimal(0))
    epf, eps = rupees(pf), rupees(capped * INDIA.eps_rate)
    return Member(slip.employee.uan, slip.employee.name, rupees(gross), rupees(wages), rupees(capped), rupees(capped),
                  epf, eps, epf - eps, ncp_days(slip))


def in_return(slip: Payslip) -> Member | None:
    """The slip's member line when it goes in this month's return: PF deducted and a UAN to file it under."""
    return member(slip) if slip.employee.uan else None


def build(slips: list[Payslip]) -> tuple[str, list[str]]:
    """The ECR text, and warnings for the slips left out. A member with no UAN yet is not filed automatically
    later: once the UAN is assigned, file a supplementary ECR for this month with their line."""
    # shortcut: arrears go into this month's wages; EPFO wants them in a separate arrear ECR. Fine while arrears
    # are rare; upgrade before a company-wide revision is paid with arrears.
    lines, warnings = [], []
    for s in slips:
        m = member(s)
        if m is None:
            continue
        if not s.employee.uan:
            warnings.append(f"{s.employee.id} {s.employee.name}: no UAN yet, left out of this return; file a "
                            f"supplementary ECR for {s.period} once the UAN is assigned")
            continue
        lines.append(m.line())
    return "\n".join(lines) + ("\n" if lines else ""), warnings


def totals(slips: list[Payslip]) -> dict[str, int]:
    """The challan for this month's return (A/c 1 EPF, A/c 10 EPS, A/c 21 EDLI, A/c 2 admin): the same members
    as `build`, so the challan matches the return."""
    members = [m for m in (in_return(s) for s in slips) if m is not None]
    edli_wages = sum(m.edli_wages for m in members)
    epf_wages = sum(m.epf_wages for m in members)
    return {
        "ac1_epf": sum(m.epf + m.diff for m in members),
        "ac10_eps": sum(m.eps for m in members),
        "ac21_edli": rupees(edli_wages * INDIA.edli_rate),
        "ac2_admin": max(rupees(epf_wages * INDIA.pf_admin_rate), 500),  # EPFO minimum per establishment
    }
