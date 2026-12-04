from datetime import date
from typing import Any

from cg_common.events import publish_event
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.catalogue import POLICIES
from cg_portal.clients import gateway, sovereign
from cg_portal.models import PolicyChange, PolicyValue


async def push_values(session: AsyncSession) -> None:
    rows = {row.key: row.value.get("v") for row in await session.scalars(select(PolicyValue))}
    gateway_values = {
        POLICIES[key].remote_key: value
        for key, value in rows.items()
        if key in POLICIES and POLICIES[key].target == "gateway"
    }
    sovereign_values = {
        POLICIES[key].remote_key: int(value)
        for key, value in rows.items()
        if key in POLICIES and POLICIES[key].target == "sovereign"
    }
    await gateway("PUT", "/internal/policies", json={"values": gateway_values})
    await sovereign("PUT", "/internal/rules", json={"values": sovereign_values})


def _today() -> date:
    return date.today()


async def apply_due_changes(session: AsyncSession, today: date | None = None) -> list[str]:
    day = today or _today()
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
