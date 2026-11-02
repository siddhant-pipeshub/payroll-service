"""Settings from config/payroll.toml (or the file PAYROLL_CONFIG names)."""

import functools
import os
import tomllib
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent.parent / "config" / "payroll.toml"


class ConfigError(ValueError):
    pass


@functools.cache
def settings(path: Path | None = None) -> dict:
    path = Path(path or os.environ.get("PAYROLL_CONFIG") or DEFAULT)
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except FileNotFoundError:
        raise ConfigError(f"no payroll config at {path}") from None
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path}: {e}") from None
    for section in ("calendar", "offices"):
        if section not in data:
            raise ConfigError(f"{path}: missing [{section}]")
    if not 1 <= data["calendar"].get("lock_day", 0) <= 28:
        raise ConfigError(f"{path}: calendar.lock_day must be a day between 1 and 28")
    for code, office in data["offices"].items():
        for key in ("city", "country", "currency"):
            if key not in office:
                raise ConfigError(f"{path}: offices.{code} has no {key}")
    return data


def lock_day() -> int:
    return settings()["calendar"]["lock_day"]
