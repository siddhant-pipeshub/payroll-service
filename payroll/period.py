"""A pay period is one calendar month."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True, order=True)
class Period:
    year: int
    month: int

    def __post_init__(self):
        if not 1 <= self.month <= 12:
            raise ValueError(f"month {self.month} is not between 1 and 12")

    @classmethod
    def parse(cls, text: str) -> Period:
        year, month = text.split("-")
        return cls(int(year), int(month))

    @classmethod
    def of(cls, day: date) -> Period:
        return cls(day.year, day.month)

    @property
    def days(self) -> int:
        return calendar.monthrange(self.year, self.month)[1]

    @property
    def first(self) -> date:
        return date(self.year, self.month, 1)

    @property
    def last(self) -> date:
        return date(self.year, self.month, self.days)

    def lock_date(self, lock_day: int) -> date:
        """Payroll inputs for this month close on this day; later changes go to next month."""
        return date(self.year, self.month, lock_day)

    @property
    def pay_date(self) -> date:
        """The last working day (Monday to Friday) of the month. Public holidays are not taken into account:
        Treasury moves the transfer by hand when the last weekday is a bank holiday."""
        day = self.last
        while day.weekday() >= 5:
            day -= timedelta(days=1)
        return day

    def previous(self) -> Period:
        return Period(self.year - 1, 12) if self.month == 1 else Period(self.year, self.month - 1)

    def next(self) -> Period:
        return Period(self.year + 1, 1) if self.month == 12 else Period(self.year, self.month + 1)

    def contains(self, day: date) -> bool:
        return self.first <= day <= self.last

    def months_since(self, start: Period) -> list[Period]:
        """The periods from `start` up to, but not including, this one."""
        out, p = [], start
        while p < self:
            out.append(p)
            p = p.next()
        return out

    def __str__(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"
