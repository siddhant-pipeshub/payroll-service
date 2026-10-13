# payroll-service

Lumenfold's monthly payroll for the Bengaluru, London and Toronto offices (US payroll runs on the provider):
one payslip per employee, the payroll register that Accounting reconciles, and the bank transfer file that
Treasury uploads.

```sh
python -m payroll payslip E1011 2026-10           # one payslip
python -m payroll run 2026-11                     # the Bengaluru register for November
python -m payroll run 2026-11 --office LON --bank-file out/lon-2026-11.csv
pip install -e '.[dev]' && pytest
```

`data/sample_employees.csv` is a sample for local runs (columns as in `payroll/employees.py`). Real employee
data never goes in this repo.

## Layout

| Module | What it does |
|---|---|
| `payroll/payslip.py` | One payslip: monthly pay, the Indian salary structure, the other offices |
| `payroll/proration.py` | Part months (joining and leaving months) and leave encashment |
| `payroll/money.py` | Rounding and formatting |
| `payroll/register.py`, `payroll/bankfile.py` | The register and the bank transfer file for one office |
| `payroll/offices.py` | Offices and currencies |

## Rules

The payroll rules come from People Operations' payroll policy. The engineering summary is the Confluence page
"payroll-service: payroll rules" (SRE space); incidents are in Jira (SRE) and #eng. Ask there before changing a
rule in code.

Owner: Billing Platform. On-call: see "payroll-service on-call" in Confluence.
