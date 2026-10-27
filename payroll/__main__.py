"""python -m payroll payslip <employee-id> <YYYY-MM> | run <YYYY-MM> [--office BLR] [--bank-file PATH]"""

import argparse
from pathlib import Path

from . import employees, register
from .bankfile import bank_file
from .offices import OFFICES
from .payslip import build_payslip, render
from .period import Period


def main() -> None:
    ap = argparse.ArgumentParser(prog="payroll", description=__doc__)
    ap.add_argument("--employees", type=Path, default=employees.SAMPLE)
    sub = ap.add_subparsers(dest="cmd", required=True)
    one = sub.add_parser("payslip")
    one.add_argument("employee")
    one.add_argument("period", type=Period.parse)
    run = sub.add_parser("run")
    run.add_argument("period", type=Period.parse)
    run.add_argument("--office", default="BLR", choices=sorted(OFFICES))
    run.add_argument("--bank-file", type=Path)
    args = ap.parse_args()
    staff = employees.load(args.employees)
    if args.cmd == "payslip":
        emp = next(e for e in staff if e.id == args.employee)
        print(render(build_payslip(emp, args.period)))
        return
    slips = [build_payslip(e, args.period) for e in staff if e.office == args.office and e.active_in(args.period)]
    print(register.render(slips))
    if args.bank_file:
        args.bank_file.parent.mkdir(parents=True, exist_ok=True)
        args.bank_file.write_text(bank_file(slips))


main()
