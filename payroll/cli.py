"""python -m payroll <command> ...

  payslip <employee-id> <YYYY-MM>                      one payslip
  run <YYYY-MM> [--office BLR] [--bank-file PATH] [--payment-file PATH]
                                                       the register for one office, the bank transfer summary
                                                       and the payment file in the bank's format
  (payslip and run read the month's inputs from data/inputs/YYYY-MM.csv, or --inputs PATH)
  journal <YYYY-MM> [--office BLR] [--out PATH]        the month's ledger entry for Accounting
  ecr <YYYY-MM> [--out PATH]                           the EPFO provident fund return (Bengaluru)
  variance <YYYY-MM> [--office BLR] [--threshold 5]    what changed since last month, before the lock
  export <YYYY-MM> --out DIR [--office BLR] [--format json|html]   payslips for the employee portal
  check                                                check the employee file and say what is wrong
"""

import argparse
import sys
from decimal import Decimal
from pathlib import Path

from . import arrears, ecr, employees, export, inputs, journal, payments, register, variance
from .bankfile import bank_file
from .offices import OFFICES
from .payslip import build_payslip, render
from .period import Period


def find(staff: list, emp_id: str):
    for e in staff:
        if e.id == emp_id:
            return e
    raise SystemExit(f"no employee {emp_id} in the employee file")


def month_inputs(args, staff) -> inputs.Inputs:
    try:
        return inputs.load(args.inputs or inputs.path_for(args.period), args.period, staff)
    except inputs.InputsError as e:
        print(e, file=sys.stderr)
        raise SystemExit(2)


def cmd_payslip(args, staff) -> None:
    print(render(build_payslip(find(staff, args.employee), args.period, month_inputs(args, staff))))


def cmd_run(args, staff) -> None:
    month = month_inputs(args, staff)
    paid = [e for e in staff if e.office == args.office and arrears.in_payroll(e, args.period)]
    slips = [build_payslip(e, args.period, month) for e in paid]
    print(register.render(slips))
    for e in paid:
        for message in month.for_employee(e).rejected:
            print(f"note: {message}", file=sys.stderr)
    for e in staff:
        if e.office == args.office and arrears.joined_after_lock(e, args.period):
            print(f"note: {e.id} joined on {e.join_date}, after the lock: paid with {args.period.next()}", file=sys.stderr)
    if args.bank_file:
        args.bank_file.parent.mkdir(parents=True, exist_ok=True)
        args.bank_file.write_text(bank_file(slips))
    if args.payment_file:
        text, missing = payments.build(slips, args.office)
        args.payment_file.parent.mkdir(parents=True, exist_ok=True)
        args.payment_file.write_text(text)
        for s in missing:
            print(f"note: {s.employee.id} {s.employee.name} has no bank details: pay {s.net_pay:.2f} by hand",
                  file=sys.stderr)


def office_slips(args, staff, period: Period | None = None) -> list:
    period = period or args.period
    try:
        month = inputs.load(inputs.path_for(period) if period != args.period or not args.inputs else args.inputs,
                            period, staff)
    except inputs.InputsError as e:
        print(e, file=sys.stderr)
        raise SystemExit(2)
    return [build_payslip(e, period, month) for e in staff if e.office == args.office and arrears.in_payroll(e, period)]


def cmd_variance(args, staff) -> None:
    previous = office_slips(args, staff, args.period.previous())
    current = office_slips(args, staff)
    print(variance.render(previous, current, OFFICES[args.office].currency, args.threshold))


def cmd_journal(args, staff) -> None:
    slips = office_slips(args, staff)
    print(journal.render(slips, OFFICES[args.office].currency))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(journal.export(slips, args.office, args.period))


def cmd_ecr(args, staff) -> None:
    args.office = next(code for code, o in OFFICES.items() if o.india)
    slips = office_slips(args, staff)
    text, warnings = ecr.build(slips)
    for w in warnings:
        print(f"note: {w}", file=sys.stderr)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text)
    else:
        print(text, end="")
    print("challan: " + ", ".join(f"{k} ₹{v:,}" for k, v in ecr.totals(slips).items()), file=sys.stderr)


def cmd_export(args, staff) -> None:
    written = export.write_all(office_slips(args, staff), args.out, args.format)
    print(f"{len(written)} payslips written to {args.out}")


def cmd_check(args, staff) -> None:
    by_office = {code: sum(1 for e in staff if e.office == code) for code in sorted(OFFICES)}
    print(f"{args.employees}: {len(staff)} employees ok ({', '.join(f'{k} {v}' for k, v in by_office.items())})")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="payroll", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--employees", type=Path, default=employees.SAMPLE)
    ap.add_argument("--revisions", type=Path, help="salary revisions (default for the sample: data/sample_revisions.csv)")
    ap.add_argument("--inputs", type=Path, help="the month's inputs (default: data/inputs/YYYY-MM.csv)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    one = sub.add_parser("payslip")
    one.add_argument("employee")
    one.add_argument("period", type=Period.parse)
    one.set_defaults(func=cmd_payslip)
    run = sub.add_parser("run")
    run.add_argument("period", type=Period.parse)
    run.add_argument("--office", default="BLR", choices=sorted(OFFICES))
    run.add_argument("--bank-file", type=Path)
    run.add_argument("--payment-file", type=Path)
    run.set_defaults(func=cmd_run)
    entry = sub.add_parser("journal")
    entry.add_argument("period", type=Period.parse)
    entry.add_argument("--office", default="BLR", choices=sorted(OFFICES))
    entry.add_argument("--out", type=Path)
    entry.set_defaults(func=cmd_journal)
    pf = sub.add_parser("ecr")
    pf.add_argument("period", type=Period.parse)
    pf.add_argument("--out", type=Path)
    pf.set_defaults(func=cmd_ecr)
    var = sub.add_parser("variance")
    var.add_argument("period", type=Period.parse)
    var.add_argument("--office", default="BLR", choices=sorted(OFFICES))
    var.add_argument("--threshold", type=Decimal, default=Decimal(5), help="percent change in net pay to flag")
    var.set_defaults(func=cmd_variance)
    exp = sub.add_parser("export")
    exp.add_argument("period", type=Period.parse)
    exp.add_argument("--office", default="BLR", choices=sorted(OFFICES))
    exp.add_argument("--format", default="json", choices=sorted(export.WRITERS))
    exp.add_argument("--out", type=Path, required=True)
    exp.set_defaults(func=cmd_export)
    sub.add_parser("check").set_defaults(func=cmd_check)
    return ap


def main(argv: list[str] | None = None) -> None:
    args = parser().parse_args(argv)
    try:
        staff = employees.load(args.employees, args.revisions)
    except employees.EmployeeDataError as e:
        print(e, file=sys.stderr)
        raise SystemExit(2)
    args.func(args, staff)
