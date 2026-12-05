from pathlib import Path
from typing import Any

import yaml
from cg_common.policy import SNAPSHOT_KEY, PolicySnapshot
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.models import PolicyValue
from cg_gateway.sandbox import sandbox_call

FEES = yaml.safe_load((Path(__file__).parent / "fees.yaml").read_text())

DEFAULTS: dict[str, Any] = {
    "citizen_quota.railways": 0.3,
    "citizen_quota.wildlife": 0.3,
    "quota.release_hours": 48,
    "consent.lifetime_minutes": 30,
    "partner.default_rate_limit": 60,
    "limits.seats_per_traveller_per_run": 1,
    "limits.train_bookings_per_traveller_per_day": 2,
    "limits.permits_per_traveller_per_day": 2,
    **{f"fee.{action}": fee for action, fee in FEES["partner"].items()},
}


async def policy_value(session: AsyncSession, key: str) -> Any:
    row = await session.get(PolicyValue, key)
    if row is not None and "v" in row.value:
        return row.value["v"]
    return DEFAULTS[key]


async def set_policy_value(session: AsyncSession, key: str, value: Any) -> None:
    if key not in DEFAULTS:
        raise KeyError(key)
    row = await session.get(PolicyValue, key)
    if row is None:
        session.add(PolicyValue(key=key, value={"v": value}))
    else:
        row.value = {"v": value}


async def applied_version(session: AsyncSession) -> int:
    """The policy version this gateway last applied; locks it until the transaction ends."""
    row = await session.get(PolicyValue, SNAPSHOT_KEY, with_for_update=True)
    return int(row.value.get("version", 0)) if row else 0


async def record_snapshot(session: AsyncSession, snapshot: PolicySnapshot) -> None:
    marker = {"version": snapshot.version, "change_id": snapshot.change_id}
    row = await session.get(PolicyValue, SNAPSHOT_KEY)
    if row is None:
        session.add(PolicyValue(key=SNAPSHOT_KEY, value=marker))
    else:
        row.value = marker


QUOTA_KEYS = ("citizen_quota.railways", "citizen_quota.wildlife", "quota.release_hours")


async def push_quota(session: AsyncSession) -> None:
    payload = {
        "railways_ratio": await policy_value(session, "citizen_quota.railways"),
        "wildlife_ratio": await policy_value(session, "citizen_quota.wildlife"),
        "release_hours": await policy_value(session, "quota.release_hours"),
    }
    await sandbox_call("PUT", "/admin/quota", json=payload)
