import pytest

from payroll.cli import main


def test_payslip(capsys):
    main(["payslip", "E1013", "2026-11"])
    out = capsys.readouterr().out
    assert "Nisha Bhat" in out and "Net pay" in out


def test_run_writes_the_bank_file(tmp_path, capsys):
    target = tmp_path / "out" / "blr-2026-11.csv"
    main(["run", "2026-11", "--bank-file", str(target)])
    assert capsys.readouterr().out.splitlines()[-1].startswith("TOTAL")
    assert target.read_text().startswith("employee_id,name,amount\n")


def test_check(capsys):
    main(["check"])
    assert "employees ok" in capsys.readouterr().out


def test_unknown_employee():
    with pytest.raises(SystemExit, match="no employee E0000"):
        main(["payslip", "E0000", "2026-11"])


def test_bad_employee_file_exits_2(tmp_path, capsys):
    bad = tmp_path / "e.csv"
    bad.write_text("id,name,office,annual_ctc,join_date,exit_date,tds_rate\nE1,A,BLR,x,2026-01-01,,0.1\n")
    with pytest.raises(SystemExit) as err:
        main(["--employees", str(bad), "check"])
    assert err.value.code == 2 and "annual_ctc 'x' is not a number" in capsys.readouterr().err
