from datetime import date
from decimal import Decimal

from payroll import variance
from payroll.inputs import Input, Inputs
from payroll.models import Employee, Revision
from payroll.payslip import build_payslip
from payroll.period import Period

NOV, DEC = Period(2026, 11), Period(2026, 12)


def emp(emp_id="E1", ctc=1200000, **kw):
    kw.setdefault("join_date", date(2025, 1, 1))
    kw.setdefault("tds_rate", Decimal("0.1"))
    return Employee(emp_id, "A Person", Decimal(ctc), **kw)


def slips(period, *people, inputs=None):
    return [build_payslip(e, period, inputs) for e in people]


def reasons(changes):
    return {c.employee_id: c.reasons for c in changes}


def test_nothing_changed():
    assert variance.compare(slips(NOV, emp()), slips(DEC, emp())) == []


def test_joiner_leaver_and_first_full_month():
    joiner = emp("E2", join_date=date(2026, 11, 10))
    leaver = emp("E3", exit_date=date(2026, 11, 30))
    newcomer = emp("E4", join_date=date(2026, 12, 1))
    got = reasons(variance.compare(slips(NOV, joiner, leaver), slips(DEC, joiner, newcomer)))
    assert got == {"E2": ["first full month"], "E3": ["left"], "E4": ["joined"]}


def test_revision_and_one_off_lines():
    r = Revision(date(2026, 10, 1), Decimal(1100000), Decimal(1200000), DEC)
    revised = emp(revisions=(r,))
    bonus = Inputs(DEC, [Input("E1", "BONUS", "SPOT", Decimal(10000))])
    got = reasons(variance.compare(slips(NOV, revised), slips(DEC, revised, inputs=bonus)))
    assert got == {"E1": ["CTC 1,100,000 -> 1,200,000", "+BONUS_SPOT", "+REV_ARR"]}


def test_unexplained_change_over_the_threshold():
    before, after = emp(), emp(ctc=1300000)  # CTC changed in the employee file with no revision
    (change,) = variance.compare(slips(NOV, before), slips(DEC, after))
    assert change.reasons == ["CTC 1,200,000 -> 1,300,000"]
    (change,) = variance.compare(slips(NOV, emp()), slips(DEC, emp(tds_rate=Decimal("0.3"))))
    assert change.reasons == ["no reason found: check"] and change.percent == Decimal("-22.3")
    assert variance.compare(slips(NOV, emp()), slips(DEC, emp(tds_rate=Decimal("0.3")))) != []
    assert variance.compare(slips(NOV, emp()), slips(DEC, emp(tds_rate=Decimal("0.3"))), Decimal(30)) == []


def test_render_has_the_summary():
    text = variance.render(slips(NOV, emp()), slips(DEC, emp(), emp("E2", join_date=date(2026, 12, 1))), "INR")
    assert "headcount" in text and "E2" in text and "joined" in text


def test_joiner_after_lock_shows_the_arrears():
    late = emp("E5", join_date=date(2026, 11, 27))
    assert reasons(variance.compare([], slips(DEC, late))) == {"E5": ["joined", "+JOIN_ARR"]}
