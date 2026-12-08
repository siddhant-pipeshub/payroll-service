from datetime import date
from decimal import Decimal

import pytest

from payroll import employees, journal
from payroll.countries import singapore
from payroll.models import Employee
from payroll.payslip import build_payslip
from payroll.period import Period

DEC = Period(2026, 12)


def emp(ctc, born=date(1990, 4, 12), residency="citizen"):
    return Employee("E4", "A", Decimal(ctc), date(2026, 1, 1), office="SIN", date_of_birth=born, residency=residency)


def codes(lines):
    return {line.code: line.shown for line in lines}


def test_citizen_above_the_ceiling():
    slip = build_payslip(emp(132000), DEC)  # 11,000 a month; CPF on 8,000
    assert codes(slip.lines) == {"BASE": Decimal("11000.00"), "CPF": Decimal("1600.00")}
    assert codes(slip.employer) == {"ER_CPF": Decimal("1360.00"), "ER_SDL": Decimal("11.25")}
    assert slip.currency == "SGD"


def test_rounding_total_to_the_dollar_and_employee_share_down():
    employee, employer = singapore.cpf(emp(0), DEC, Decimal("4321.55"))
    # total 37% = 1598.97 -> 1599; employee 20% = 864.31 -> 864; employer the rest
    assert (employee, employer) == (Decimal(864), Decimal(735))


@pytest.mark.parametrize("wages, expected", [
    ("40", (0, 0)),  # S$50 or less: nothing
    ("400", (0, 68)),  # up to S$500: employer only
    ("600", (60, 102)),  # S$500-750: employee 0.6 x (600 - 500)
])
def test_low_wages(wages, expected):
    assert singapore.cpf(emp(0), DEC, Decimal(wages)) == tuple(Decimal(x) for x in expected)


def test_age_band_changes_the_month_after_the_birthday():
    born = date(1971, 3, 15)  # 55 on 15 March 2026
    assert singapore.age_for(born, Period(2026, 3)) == 54
    assert singapore.age_for(born, Period(2026, 4)) == 55
    march, april = (singapore.cpf(emp(0, born), Period(2026, m), Decimal(5000)) for m in (3, 4))
    assert march == (Decimal(1000), Decimal(850)) and april == (Decimal(900), Decimal(800))


def test_foreigners_pay_no_cpf_but_sdl_is_due():
    slip = build_payslip(emp(150000, residency="foreigner"), DEC)
    assert "CPF" not in codes(slip.lines) and codes(slip.employer) == {"ER_CPF": Decimal("0.00"), "ER_SDL": Decimal("11.25")}


def test_sdl_minimum():
    assert singapore.sdl(Decimal(500), DEC) == Decimal(2)


def test_journal_balances():
    postings = journal.postings([build_payslip(emp(132000), DEC)])
    assert sum(p.debit for p in postings) == sum(p.credit for p in postings)


def test_sample_singapore_staff():
    staff = [e for e in employees.load() if e.office == "SIN"]
    assert [(e.id, e.residency) for e in staff] == [("E4001", "citizen"), ("E4002", "pr3"), ("E4003", "foreigner")]


def test_residency_is_required_in_singapore(tmp_path):
    path = tmp_path / "e.csv"
    path.write_text("id,name,office,annual_ctc,join_date,exit_date,tds_rate,residency,date_of_birth\n"
                    "E1,A,SIN,1000,2025-01-01,,0,,\nE2,B,SIN,1000,2025-01-01,,0,pr3,\n")
    with pytest.raises(employees.EmployeeDataError) as err:
        employees.load(path)
    assert [p.split(": ", 1)[1] for p in err.value.problems] == [
        "residency must be one of citizen, foreigner, pr1, pr2, pr3 in SIN", "date_of_birth is needed for CPF"]
