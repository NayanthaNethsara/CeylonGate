from datetime import date
from typing import Any

from cg_common.events import publish_event
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal import clock
from cg_portal.catalogue import POLICIES
from cg_portal.clients import gateway, sovereign
from cg_portal.models import PolicyChange, PolicyValue


async def snapshot_version(session: AsyncSession) -> tuple[int, str | None]:
    """The policy version and the approved change that produced it.

    Every applied change raises one key's version by one, so the sum over all keys only grows.
    """
    version = await session.scalar(select(func.coalesce(func.sum(PolicyValue.version), 0)))
    latest = await session.scalar(
        select(PolicyChange.id)
        .where(PolicyChange.applied.is_(True))
        .order_by(PolicyChange.effective_from.desc(), PolicyChange.decided_at.desc())
        .limit(1)
    )
    return int(version or 0), latest


async def push_values(session: AsyncSession) -> None:
    """Send the current policy to the gateway and the sovereign agent.

    Safe to repeat: an enforcer ignores a version it already holds, so the policy job calls this
    on every run and any enforcer that missed a push catches up.
    """
    rows = {row.key: row.value.get("v") for row in await session.scalars(select(PolicyValue))}
    version, change_id = await snapshot_version(session)

    def values_for(target: str) -> dict[str, Any]:
        return {
            POLICIES[key].remote_key: int(value) if target == "sovereign" else value
            for key, value in rows.items()
            if key in POLICIES and POLICIES[key].target == target
        }

    for target, call, path in (
        ("gateway", gateway, "/internal/policies"),
        ("sovereign", sovereign, "/internal/rules"),
    ):
        snapshot = {"version": version, "change_id": change_id, "values": values_for(target)}
        await call("PUT", path, json=snapshot)


async def apply_due_changes(session: AsyncSession, today: date | None = None) -> list[str]:
    day = today or clock.today()
    due = list(
        await session.scalars(
            select(PolicyChange).where(
                PolicyChange.status == "approved",
                PolicyChange.applied.is_(False),
                PolicyChange.effective_from <= day,
            )
        )
    )
    for change in due:
        value = await session.get(PolicyValue, change.key)
        if value is None:
            session.add(
                PolicyValue(
                    key=change.key,
                    value=change.new_value,
                    effective_from=change.effective_from,
                    set_by_change_id=change.id,
                )
            )
        else:
            value.value = change.new_value
            value.version += 1
            value.effective_from = change.effective_from
            value.set_by_change_id = change.id
        change.applied = True
    await session.commit()
    if due:
        await push_values(session)
        for change in due:
            await publish_event("policy.effective", {"key": change.key, "change_id": change.id})
    return [change.id for change in due]


def current_value(row: PolicyValue | None, key: str) -> Any:
    return row.value.get("v") if row else POLICIES[key].default


async def read_value(session: AsyncSession, key: str) -> Any:
    """The value in force for a key, or its default if none is stored."""
    return current_value(await session.get(PolicyValue, key), key)
