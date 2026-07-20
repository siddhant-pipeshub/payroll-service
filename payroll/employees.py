"""Read employees from a CSV file (data/sample_employees.csv has the columns)."""

import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

from .models import Employee

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample_employees.csv"


def load(path: Path = SAMPLE) -> list[Employee]:
    with open(path, newline="") as f:
        return [
            Employee(
                id=row["id"],
                name=row["name"],
                annual_ctc=Decimal(row["annual_ctc"]),
                join_date=date.fromisoformat(row["join_date"]),
                exit_date=date.fromisoformat(row["exit_date"]) if row["exit_date"] else None,
                office=row["office"],
                tds_rate=Decimal(row["tds_rate"] or "0"),
                unused_leave_days=int(row.get("unused_leave_days") or 0),
            )
            for row in csv.DictReader(f)
        ]
