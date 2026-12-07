from datetime import date
from decimal import Decimal

from payroll import ecr, employees
from payroll.models import Employee
from payroll.payslip import build_payslip
from payroll.period import Period

NOV = Period(2026, 11)


def emp(ctc=1200000, join=date(2025, 1, 1), uan="100000000001", **kw):
    return Employee("E1", "Asha Rao", Decimal(ctc), join, uan=uan, **kw)


def test_member_line():
    text, warnings = ecr.build([build_payslip(emp(), NOV)])
    assert text == "100000000001#~#ASHA RAO#~#100000#~#40000#~#15000#~#15000#~#4800#~#1250#~#3550#~#0#~#0\n"
    assert warnings == []


def test_below_the_wage_ceiling():
    m = ecr.member(build_payslip(emp(ctc=300000), NOV))  # 10,000 basic
    assert (m.epf_wages, m.eps_wages, m.epf, m.eps, m.diff) == (10000, 10000, 1200, 833, 367)


def test_ncp_days_for_joiners_and_leavers():
    assert ecr.member(build_payslip(emp(join=date(2026, 11, 16)), NOV)).ncp_days == 15
    assert ecr.member(build_payslip(emp(exit_date=date(2026, 11, 10)), NOV)).ncp_days == 20


def test_no_uan_is_left_out_with_a_warning():
    text, warnings = ecr.build([build_payslip(emp(uan=""), NOV)])
    assert text == "" and warnings == ["E1 Asha Rao: no UAN yet, left out of this return; file a supplementary ECR "
                                       "for 2026-11 once the UAN is assigned"]


def test_challan_totals():
    t = ecr.totals([build_payslip(emp(), NOV), build_payslip(emp(ctc=300000), NOV)])
    assert t == {"ac1_epf": 4800 + 3550 + 1200 + 367, "ac10_eps": 1250 + 833, "ac21_edli": 125, "ac2_admin": 500}


def test_sample_uans():
    staff = employees.load()
    assert all(len(e.uan) == 12 for e in staff if e.office == "BLR" and e.id != "E1014")
    assert all(not e.uan for e in staff if e.office != "BLR")
