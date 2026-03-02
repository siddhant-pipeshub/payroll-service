# payroll-service

Lumenfold's monthly payroll for the Bengaluru office: one payslip per employee, the payroll register that
Accounting reconciles, and the bank transfer file that Treasury uploads.

```sh
python -m payroll payslip E1001 2026-03          # one payslip
python -m payroll run 2026-03                    # the register for the month
pytest
```

`data/sample_employees.csv` is an anonymised sample for local runs. Real employee data never goes in this repo.

Owner: Billing Platform (#eng). The rules the code follows come from People Operations' payroll policy.
