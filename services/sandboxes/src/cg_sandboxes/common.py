import secrets
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from cg_common.errors import CGError
from cg_common.quota import Allocation
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sandboxes.models import QuotaSetting

COLOMBO = ZoneInfo("Asia/Colombo")

Channel = Literal["partner", "citizen"]


@dataclass(frozen=True)
class QuotaPolicy:
    railways_ratio: float = 0.3
    wildlife_ratio: float = 0.3
    release_hours: int = 48


QUOTA_KEYS = {
    "citizen_quota.railways": "railways_ratio",
    "citizen_quota.wildlife": "wildlife_ratio",
    "quota.release_hours": "release_hours",
}


async def quota_policy(session: AsyncSession) -> QuotaPolicy:
    rows = {row.key: row.value for row in await session.scalars(select(QuotaSetting))}
    defaults = QuotaPolicy()
    return QuotaPolicy(
        railways_ratio=rows.get("citizen_quota.railways", defaults.railways_ratio),
        wildlife_ratio=rows.get("citizen_quota.wildlife", defaults.wildlife_ratio),
        release_hours=int(rows.get("quota.release_hours", defaults.release_hours)),
    )


def now_colombo() -> datetime:
    return datetime.now(COLOMBO)


def departure_at(day: date, at: time) -> datetime:
    return datetime.combine(day, at, tzinfo=COLOMBO)


def available(allocation: Allocation, channel: str, departure: datetime, release_hours: int) -> int:
    return allocation.available_for(channel, departure, now_colombo(), release_hours)


def ensure_capacity(
    allocation: Allocation, channel: str, departure: datetime, units: int, release_hours: int
) -> None:
    if units <= available(allocation, channel, departure, release_hours):
        return
    if channel == "partner" and units <= allocation.total_available:
        raise CGError(
            "NO_PARTNER_AVAILABILITY", "Remaining places are kept for citizens on this date"
        )
    raise CGError("NO_AVAILABILITY", "Not enough places left")


def reference(prefix: str) -> str:
    return f"{prefix}-{secrets.randbelow(9000) + 1000}-{secrets.randbelow(9000) + 1000}"
