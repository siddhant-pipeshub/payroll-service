import json
from datetime import date
from decimal import Decimal

from payroll import export
from payroll.cli import main
from payroll.models import Employee
from payroll.payslip import build_payslip
from payroll.period import Period

NOV = Period(2026, 11)


def slip(name="Asha Rao"):
    return build_payslip(Employee("E1", name, Decimal(1200000), date(2025, 1, 1), tds_rate=Decimal("0.1")), NOV)


def test_json():
    data = json.loads(export.to_json(slip()))
    assert data["version"] == 2 and data["period"] == "2026-11" and data["pay_date"] == "2026-11-30"
    assert data["lines"][0] == {"code": "BASIC", "label": "Basic", "kind": "earning", "amount": "40000.00"}
    assert data["totals"] == {"earnings": "100000.00", "deductions": "14520.00", "net_pay": "85480.00"}
    assert {c["code"] for c in data["employer_contributions"]} >= {"ER_EPS", "ER_EPF"}


def test_html_escapes_names():
    page = export.to_html(slip("Ravi <script>"))
    assert "Ravi &lt;script&gt;" in page and "<script>" not in page
    assert "Payslip for November 2026" in page and "₹85,480.00" in page


def test_cli_writes_one_file_per_payslip(tmp_path, capsys):
    main(["export", "2026-11", "--office", "LON", "--format", "html", "--out", str(tmp_path)])
    assert sorted(p.name for p in tmp_path.iterdir()) == ["E2001-2026-11.html", "E2002-2026-11.html"]
    assert "2 payslips written" in capsys.readouterr().out
