"""The offices whose payroll runs here (config/payroll.toml). US payroll (San Francisco, New York) runs on the
payroll provider."""

from dataclasses import dataclass

from .config import settings


@dataclass(frozen=True)
class Office:
    code: str
    city: str
    currency: str
    country: str = "IN"
    state: str = ""  # Indian state (professional tax, labour welfare fund) or Canadian province
    debit_account: str = ""  # the company account salaries are paid from

    @property
    def india(self) -> bool:
        """Indian salary structure: basic, HRA, special allowance, PF, professional tax, TDS."""
        return self.country == "IN"


def load() -> dict[str, Office]:
    return {
        code: Office(code, o["city"], o["currency"], o["country"], o.get("state", ""), o.get("debit_account", ""))
        for code, o in settings()["offices"].items()
    }


OFFICES = load()
