"""One employee's payslip for one month."""

from decimal import Decimal
from pathlib import Path

from . import arrears
from .countries import canada, india, singapore, uk
from .inputs import DIR as INPUTS_DIR, NONE, Inputs, taxable_in
from .models import Employee, PayLine, Payslip
from .money import fmt, to_minor
from .offices import OFFICES
from .period import Period
from .proration import leave_encashment, prorate_joiner, prorate_leaver

BASIC_SHARE = Decimal("0.40")  # basic is 40% of monthly CTC
HRA_SHARE = Decimal("0.50")  # house rent allowance is 50% of basic
PF_RATE = Decimal("0.12")  # employee provident fund contribution: 12% of basic
PROFESSIONAL_TAX = Decimal("200")  # Karnataka, per month


def monthly_pay(emp: Employee, period: Period) -> Decimal:
    """This month's share of the annual CTC, pro-rated in the joining and leaving months."""
    pay = emp.ctc_paid_in(period) / 12
    if emp.join_date > period.first:
        pay = prorate_joiner(pay, emp.join_date, period)
    if emp.exit_date is not None and emp.exit_date < period.last:
        pay = prorate_leaver(pay, emp.exit_date, period)
    return pay


def paid_in(emp: Employee, period: Period, inputs_dir: Path | None = None) -> Decimal:
    """The taxable pay an earlier month's payroll paid: salary, arrears and (when the monthly input files are
    known) bonuses and taxable reimbursements. Used to rebuild a year to date."""
    if not arrears.in_payroll(emp, period):
        return Decimal(0)
    owed = sum((amount for _, _, amount in arrears.lines(emp, period, monthly_pay)), Decimal(0))
    extra = taxable_in(emp, period, inputs_dir) if inputs_dir else Decimal(0)
    return monthly_pay(emp, period) + owed + extra


def india_lines(emp: Employee, period: Period, pay: Decimal, taxable_extra: Decimal = Decimal(0),
                arrears_due: Decimal = Decimal(0)) -> tuple[list, list]:
    """`arrears_due` is salary for earlier months (arrears.py): taxed, and its basic share pays provident fund."""
    basic = pay * BASIC_SHARE
    hra = basic * HRA_SHARE
    special = pay - basic - hra
    earnings = [("BASIC", "Basic", basic), ("HRA", "House rent allowance", hra), ("SPECIAL", "Special allowance", special)]
    if emp.exit_date is not None and period.first <= emp.exit_date <= period.last and emp.unused_leave_days:
        encashed = leave_encashment(emp.ctc_paid_in(period) / 12 * BASIC_SHARE, emp.unused_leave_days)
        earnings.append(("LEAVE", "Leave encashment", encashed))
        pay += encashed  # taxable, but not part of basic for provident fund
    pay += taxable_extra  # bonuses and taxable reimbursements: no provident fund on them either
    pay += arrears_due
    pf = (basic + arrears_due * BASIC_SHARE) * PF_RATE
    tds = (pay - pf) * emp.tds_rate
    deductions = [("PF", "Provident fund", pf), ("PT", "Professional tax", PROFESSIONAL_TAX), ("TDS", "Income tax (TDS)", tds)]
    return earnings, deductions


def build_payslip(emp: Employee, period: Period, inputs: Inputs | None = None) -> Payslip:
    if not emp.active_in(period):
        raise ValueError(f"{emp.id} is not employed in {period}")
    extra = inputs.for_employee(emp) if inputs else NONE
    owed = arrears.lines(emp, period, monthly_pay)
    owed_total = sum((amount for _, _, amount in owed), Decimal(0))
    pay = monthly_pay(emp, period)
    taxable_extra = extra.taxable + owed_total
    office = OFFICES[emp.office]
    if office.india:
        earnings, deductions = india_lines(emp, period, pay, extra.taxable, owed_total)
        employer = india.employer_lines(next(amount for code, _, amount in deductions if code == "PF"))
        lwf = india.labour_welfare(office.state, period)
        if lwf:
            deductions.append(("LWF", "Labour welfare fund", lwf[0]))
            employer.append(("ER_LWF", "Employer labour welfare fund", lwf[1]))
    elif office.country == "GB":
        earnings, deductions = uk.lines(emp, period, pay, taxable_extra)
        employer = uk.employer_lines(emp, period, pay + taxable_extra)
    elif office.country == "CA":
        # Earlier months' inputs come from the same folder as this month's, or the default one.
        history = (inputs.directory if inputs else None) or INPUTS_DIR
        pay_for = lambda p: paid_in(emp, p, history)  # noqa: E731
        earnings, deductions = canada.lines(emp, period, pay, pay_for, taxable_extra)
        employer = canada.employer_lines(emp, period, pay + taxable_extra, pay_for)
    elif office.country == "SG":
        earnings, deductions = singapore.lines(emp, period, pay, taxable_extra)
        employer = singapore.employer_lines(emp, period, pay + taxable_extra)
    else:
        earnings = [("BASE", "Base salary", pay)]
        deductions = [("TAX", "Income tax withheld", (pay + taxable_extra) * emp.tds_rate)]
        employer = []
    earnings += owed
    earnings += extra.earnings
    deductions += extra.deductions
    # Every line is rounded half up to the paisa as it is built; Payslip totals are exact sums of these lines.
    lines = tuple(PayLine(code, label, "earning", to_minor(amount)) for code, label, amount in earnings) + tuple(
        PayLine(code, label, "deduction", to_minor(amount)) for code, label, amount in deductions
    )
    return Payslip(emp, period, lines,
                   tuple(PayLine(code, label, "employer", to_minor(amount)) for code, label, amount in employer))


def render(slip: Payslip) -> str:
    cur = slip.currency
    rows = [f"Payslip {slip.period}  {slip.employee.id}  {slip.employee.name}  ({slip.employee.office})", ""]
    for line in slip.lines:
        sign = "" if line.kind == "earning" else "-"
        rows.append(f"  {line.label:<24} {sign + fmt(line.shown, cur):>16}")
    rows += ["", f"  {'Gross earnings':<24} {fmt(slip.earnings, cur):>16}",
             f"  {'Total deductions':<24} {fmt(slip.deductions, cur):>16}",
             f"  {'Net pay':<24} {fmt(slip.net_pay, cur):>16}"]
    return "\n".join(rows)
