import pytest

from payroll import config
from payroll.offices import OFFICES


def test_offices_come_from_the_config():
    assert {code: (o.city, o.currency) for code, o in OFFICES.items()} == {
        "BLR": ("Bengaluru", "INR"), "LON": ("London", "GBP"), "YYZ": ("Toronto", "CAD"), "SIN": ("Singapore", "SGD")}
    assert OFFICES["BLR"].india and not OFFICES["LON"].india


def test_lock_day():
    assert config.lock_day() == 24


@pytest.mark.parametrize("text, error", [
    ("[offices]\n", "missing [calendar]"),
    ("[calendar]\nlock_day = 30\n[offices]\n", "lock_day must be a day between 1 and 28"),
    ("[calendar]\nlock_day = 20\n[offices.X]\ncity = 'Y'\n", "offices.X has no country"),
    ("[calendar\n", "Expected"),
])
def test_bad_config(tmp_path, text, error):
    path = tmp_path / "payroll.toml"
    path.write_text(text)
    with pytest.raises(config.ConfigError, match=error.replace("[", r"\[")):
        config.settings(path)
