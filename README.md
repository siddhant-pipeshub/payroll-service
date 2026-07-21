# payroll-service

Lumenfold's monthly payroll for the Bengaluru, London and Toronto offices (US payroll runs on the provider): one payslip per employee, the payroll register that
Accounting reconciles, and the bank transfer file that Treasury uploads.

```sh
python -m payroll payslip E1001 2026-03          # one payslip
python -m payroll run 2026-03 --office LON       # the register for one office and month (default BLR)
pytest
```

`data/sample_employees.csv` is an anonymised sample for local runs. Real employee data never goes in this repo.

Owner: Billing Platform (#eng). The rules the code follows come from People Operations' payroll policy.
