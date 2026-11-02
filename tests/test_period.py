from datetime import date

import pytest

from payroll.period import Period


def test_parse_and_str():
    assert str(Period.parse("2026-03")) == "2026-03"
    with pytest.raises(ValueError):
        Period.parse("2026-13")


def test_days_and_bounds():
    feb = Period(2028, 2)
    assert feb.days == 29 and feb.first == date(2028, 2, 1) and feb.last == date(2028, 2, 29)


@pytest.mark.parametrize("period, paid", [
    (Period(2026, 10), date(2026, 10, 30)),  # 31 October is a Saturday
    (Period(2026, 5), date(2026, 5, 29)),  # 31 May is a Sunday
    (Period(2026, 11), date(2026, 11, 30)),
])
def test_pay_date_is_last_weekday(period, paid):
    assert period.pay_date == paid


def test_previous_next_and_ranges():
    assert Period(2026, 1).previous() == Period(2025, 12)
    assert Period(2026, 12).next() == Period(2027, 1)
    assert Period(2026, 3).months_since(Period(2025, 12)) == [Period(2025, 12), Period(2026, 1), Period(2026, 2)]
    assert Period(2026, 3).months_since(Period(2026, 3)) == []
    assert Period.of(date(2026, 7, 19)) == Period(2026, 7) and Period(2026, 7).contains(date(2026, 7, 31))
