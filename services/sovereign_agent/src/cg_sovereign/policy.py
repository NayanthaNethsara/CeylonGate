import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sovereign.models import RuleValue

RULES: dict[str, dict[str, Any]] = yaml.safe_load(
    (Path(__file__).parent / "rules.yaml").read_text()
)

THRESHOLD_KEYS = {
    "R1_PASSPORT_VALIDITY.months_after_arrival": ("R1_PASSPORT_VALIDITY", "months_after_arrival"),
    "R6_STAY_LENGTH.max_days": ("R6_STAY_LENGTH", "max_days"),
}


@dataclass(frozen=True)
class Flag:
    rule_id: str
    severity: str
    evidence: str

    def as_dict(self) -> dict[str, str]:
        return {"rule_id": self.rule_id, "severity": self.severity, "evidence": self.evidence}


@dataclass(frozen=True)
class TravellerFacts:
    passport_expiry: date
    full_name: str
    previous_names: list[tuple[str, date]]
    prior_overstay: bool
    watchlisted: bool


def normalised_name(name: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", name).casefold().split())


def _add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    return date(year, month, min(day.day, 28))


async def thresholds(session: AsyncSession) -> dict[str, int]:
    values = {key: int(RULES[rule][field]) for key, (rule, field) in THRESHOLD_KEYS.items()}
    for key in THRESHOLD_KEYS:
        row = await session.get(RuleValue, key)
        if row is not None and "v" in row.value:
            values[key] = int(row.value["v"])
    return values


def evaluate_traveller(
    facts: TravellerFacts, arrival: date, departure: date, limits: dict[str, int]
) -> list[Flag]:
    flags: list[Flag] = []
    months = limits["R1_PASSPORT_VALIDITY.months_after_arrival"]
    if facts.passport_expiry < _add_months(arrival, months):
        flags.append(
            Flag(
                "R1_PASSPORT_VALIDITY",
                RULES["R1_PASSPORT_VALIDITY"]["severity"],
                f"passport expires {facts.passport_expiry.isoformat()}, less than {months} months "
                f"after arrival on {arrival.isoformat()}",
            )
        )
    for name, visited in facts.previous_names:
        if normalised_name(name) != normalised_name(facts.full_name):
            flags.append(
                Flag(
                    "R2_NAME_MISMATCH",
                    RULES["R2_NAME_MISMATCH"]["severity"],
                    f"name spelling differs from record dated {visited.isoformat()}",
                )
            )
            break
    if facts.prior_overstay:
        flags.append(
            Flag(
                "R3_PRIOR_OVERSTAY",
                RULES["R3_PRIOR_OVERSTAY"]["severity"],
                "an earlier visit overstayed",
            )
        )
    if facts.watchlisted:
        flags.append(
            Flag("R4_WATCHLIST", RULES["R4_WATCHLIST"]["severity"], "passport is on the watchlist")
        )
    stay = (departure - arrival).days
    max_days = limits["R6_STAY_LENGTH.max_days"]
    if stay > max_days:
        flags.append(
            Flag(
                "R6_STAY_LENGTH",
                RULES["R6_STAY_LENGTH"]["severity"],
                f"planned stay is {stay} days, over the {max_days}-day limit",
            )
        )
    return flags


def accommodation_missing(request: dict[str, Any]) -> bool:
    accommodation = request.get("accommodation") or {}
    return not (accommodation.get("property_name") and accommodation.get("check_in"))
