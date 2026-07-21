from payroll import employees
from payroll.bankfile import bank_file
from payroll.payslip import build_payslip
from payroll.period import Period


def test_total_row_is_the_sum_of_the_rows():
    period = Period(2026, 3)
    slips = [build_payslip(e, period) for e in employees.load() if e.office == "BLR" and e.active_in(period)]
    *rows, total = bank_file(slips).strip().split("\n")[1:]
    assert total.split(",")[1] == str(len(rows))
    assert sum(float(r.split(",")[2]) for r in rows) == __import__("pytest").approx(float(total.split(",")[2]))
