"""python -m payroll <command> ...

  payslip <employee-id> <YYYY-MM>                      one payslip
  run <YYYY-MM> [--office BLR] [--bank-file PATH]      the register for one office, and the bank transfer file
  check                                                check the employee file and say what is wrong
"""

import argparse
import sys
from pathlib import Path

from . import employees, register
from .bankfile import bank_file
from .offices import OFFICES
from .payslip import build_payslip, render
from .period import Period


def find(staff: list, emp_id: str):
    for e in staff:
        if e.id == emp_id:
            return e
    raise SystemExit(f"no employee {emp_id} in the employee file")


def cmd_payslip(args, staff) -> None:
    print(render(build_payslip(find(staff, args.employee), args.period)))


def cmd_run(args, staff) -> None:
    slips = [build_payslip(e, args.period) for e in staff if e.office == args.office and e.active_in(args.period)]
    print(register.render(slips))
    if args.bank_file:
        args.bank_file.parent.mkdir(parents=True, exist_ok=True)
        args.bank_file.write_text(bank_file(slips))


def cmd_check(args, staff) -> None:
    by_office = {code: sum(1 for e in staff if e.office == code) for code in sorted(OFFICES)}
    print(f"{args.employees}: {len(staff)} employees ok ({', '.join(f'{k} {v}' for k, v in by_office.items())})")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="payroll", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--employees", type=Path, default=employees.SAMPLE)
    sub = ap.add_subparsers(dest="cmd", required=True)
    one = sub.add_parser("payslip")
    one.add_argument("employee")
    one.add_argument("period", type=Period.parse)
    one.set_defaults(func=cmd_payslip)
    run = sub.add_parser("run")
    run.add_argument("period", type=Period.parse)
    run.add_argument("--office", default="BLR", choices=sorted(OFFICES))
    run.add_argument("--bank-file", type=Path)
    run.set_defaults(func=cmd_run)
    sub.add_parser("check").set_defaults(func=cmd_check)
    return ap


def main(argv: list[str] | None = None) -> None:
    args = parser().parse_args(argv)
    try:
        staff = employees.load(args.employees)
    except employees.EmployeeDataError as e:
        print(e, file=sys.stderr)
        raise SystemExit(2)
    args.func(args, staff)
