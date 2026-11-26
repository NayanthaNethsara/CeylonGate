import secrets
from datetime import date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.quota import Allocation

COLOMBO = ZoneInfo("Asia/Colombo")

Channel = Literal["partner", "citizen"]


def now_colombo() -> datetime:
    return datetime.now(COLOMBO)


def departure_at(day: date, at: time) -> datetime:
    return datetime.combine(day, at, tzinfo=COLOMBO)


def available(allocation: Allocation, channel: str, departure: datetime) -> int:
    return allocation.available_for(
        channel, departure, now_colombo(), get_settings().quota_release_hours
    )


def ensure_capacity(allocation: Allocation, channel: str, departure: datetime, units: int) -> None:
    if units <= available(allocation, channel, departure):
        return
    if channel == "partner" and units <= allocation.total_available:
        raise CGError(
            "NO_PARTNER_AVAILABILITY", "Remaining places are kept for citizens on this date"
        )
    raise CGError("NO_AVAILABILITY", "Not enough places left")


def reference(prefix: str) -> str:
    return f"{prefix}-{secrets.randbelow(9000) + 1000}-{secrets.randbelow(9000) + 1000}"
