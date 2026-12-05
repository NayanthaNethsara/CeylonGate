from typing import Any

from cg_common.events import publish_event
from cg_common.internal import Actor
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.audit_log import append_audit


async def record_action(
    session: AsyncSession,
    by: Actor | str,
    action: str,
    resource: str,
    *,
    details: dict[str, Any] | None = None,
    event: str | None = None,
    event_data: dict[str, Any] | None = None,
) -> None:
    """Audit a change made in a ministry system and announce it on the event stream.

    `by` is the officer or citizen the portal signed for, or the name of a government service
    acting on its own (the sovereign agent carrying out a case).
    """
    if isinstance(by, str):
        actor_type, actor_id, on_behalf_of = "system", by, None
    elif by.kind == "citizen":
        actor_type, actor_id, on_behalf_of = "citizen", by.user_ref, by.user_ref
    else:
        actor_type, actor_id, on_behalf_of = "officer", by.id, None
    await append_audit(
        session,
        actor_type=actor_type,
        actor_id=actor_id,
        on_behalf_of=on_behalf_of,
        action=action,
        resource=resource,
        outcome="allowed",
        details=details,
    )
    if event:
        await publish_event(event, event_data or {})
