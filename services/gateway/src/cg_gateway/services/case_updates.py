"""Case updates from the sovereign agent (stream `cg.cases`), relayed to partners and citizens."""

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from cg_common.events import publish_event
from cg_common.outbox import add_event
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.audit_log import append_audit
from cg_gateway.models import OutboxEvent
from cg_gateway.repositories import A2ARouteRepository, PartnerRepository
from cg_gateway.services.a2a_routing import sync_route
from cg_gateway.services.webhooks import deliver_queued, enqueue_signed

logger = logging.getLogger(__name__)

CASES_STREAM = "cg.cases"
TASKS_STREAM = "cg.tasks"


async def handle_case_update(
    session: AsyncSession, event: dict[str, Any]
) -> Callable[[], Awaitable[None]] | None:
    """Sync the task's route, then return post-commit side effects so rolled-back transactions
    emit no stray SSE events or partner webhooks."""
    if event["type"] != "case.updated":
        return None  # Other case events (`case.needs_officer`) are for the portal's officers.
    body = event["data"]
    route = await A2ARouteRepository(session).get_route(body["task_id"])
    if route is None or route.partner_id != body["partner_id"]:
        logger.warning("case update %s has no matching route; skipped", event["event_id"])
        return None
    await sync_route(
        session, route, body["state"], body["status_message"], commit=False, publish=False
    )
    delivery_id: str | None = None
    if route.partner_id.startswith("usr_"):
        add_event(
            session,
            OutboxEvent,
            stream=TASKS_STREAM,
            type="task.updated",
            subject=body["task_id"],
            data={
                "user_ref": route.partner_id,
                "task_id": body["task_id"],
                "skill": body["skill"],
                "case_id": body["case_id"],
                "state": body["state"],
                "status_message": body["status_message"],
            },
        )
    else:
        partner = await PartnerRepository(session).get_partner(route.partner_id)
        if partner is not None and partner.webhook_url:
            delivery = enqueue_signed(
                session,
                partner,
                "task.updated",
                {
                    "task_id": body["task_id"],
                    "state": body["state"],
                    "status_message": body["status_message"],
                },
            )
            delivery_id = delivery.id
    # Joined with the consumer's ProcessedEvent transaction so nothing commits twice.
    await append_audit(
        session,
        actor_type="system",
        actor_id="sovereign-agent",
        action="a2a.task_updated",
        resource=body["task_id"],
        outcome="allowed",
        details={"state": body["state"], "case_id": body["case_id"], "skill": body["skill"]},
        commit=False,
    )
    event_payload = {
        "partner_id": route.partner_id,
        "task_id": route.task_id,
        "state": body["state"],
        "skill": route.skill,
    }

    async def _after_commit() -> None:
        await publish_event("case.updated", event_payload)
        if delivery_id is not None:
            await deliver_queued(delivery_id)

    return _after_commit
