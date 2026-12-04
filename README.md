# payroll-service

Lumenfold's monthly payroll for the Bengaluru, London, Toronto and Singapore offices (US payroll runs on the
provider): one payslip per employee, the payroll register that Accounting reconciles, the bank transfer file
that Treasury uploads, and the returns and exports around them.

```sh
python -m payroll payslip E1011 2026-10                       # one payslip
python -m payroll run 2026-11                                 # the Bengaluru register for November
python -m payroll run 2026-11 --office LON --bank-file out/lon-2026-11.csv --payment-file out/lon-bacs.csv
python -m payroll variance 2026-12                            # what changed since November, before the lock
python -m payroll journal 2026-11 --out out/blr-journal.csv   # the ledger entry for Accounting
python -m payroll ecr 2026-11 --out out/ecr-2026-11.txt       # the EPFO provident fund return
python -m payroll export 2026-11 --format html --out out/payslips
python -m payroll check                                       # check the employee file
pip install -e '.[dev]' && pytest
```

## Data

| File | What it is |
|---|---|
| `data/sample_employees.csv` | A sample of the employee file (columns as in `payroll/employees.py`). Real employee data never goes in this repo |
| `data/sample_revisions.csv` | Salary revisions: previous and new CTC, the month they take effect and the month they are first paid |
| `data/inputs/YYYY-MM.csv` | A month's one-off inputs: bonuses, reimbursement claims, recoveries (`payroll/inputs.py`) |
| `config/payroll.toml` | Offices, the lock day, ledger accounts. `PAYROLL_CONFIG` points at another file |

## Layout

| Module | What it does |
|---|---|
| `payroll/payslip.py` | One payslip: monthly pay, the Indian salary structure, and the other offices through `countries/` |
| `payroll/proration.py` | Part months (joining and leaving months) and leave encashment |
| `payroll/arrears.py` | Salary for earlier months: retrospective revisions, joiners after the lock day |
| `payroll/inputs.py`, `payroll/reimbursements.py` | Monthly inputs; reimbursement categories, caps and tax treatment |
| `payroll/countries/` | India employer contributions and labour welfare fund; UK NI and pension; Canada CPP and EI; Singapore CPF |
| `payroll/rates.py` | Statutory rates and thresholds by year |
| `payroll/money.py` | Rounding and formatting |
| `payroll/register.py`, `payroll/bankfile.py` | The register and the bank transfer summary for one office |
| `payroll/payments.py` | Payment files in each bank's upload format |
| `payroll/journal.py` | The payroll journal for the ledger |
| `payroll/ecr.py` | The EPFO electronic challan cum return |
| `payroll/variance.py` | Month-on-month changes for People Ops' review |
| `payroll/export.py` | Payslips as JSON and HTML for the employee portal |
| `payroll/employees.py`, `payroll/config.py`, `payroll/offices.py`, `payroll/period.py` | Employee file, settings, offices, pay periods |
| `payroll/cli.py` | `python -m payroll` |

## Rules

The payroll rules come from People Operations' payroll policy. The engineering summary is the Confluence page
"payroll-service: payroll rules" (SRE space); incidents are in Jira (SRE) and #eng. Ask there before changing a
rule in code.

The calendar: inputs close on the lock day (the 24th), salaries are paid on the last working day of the month,
and the ECR is due by the 15th of the next month.

Owner: Billing Platform. On-call: see "payroll-service on-call" in Confluence.
