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
    # An officer's decision or question is recorded under the officer's name, so their own
    # activity and the auditor's views show it; other moves are the agent's.
    # Joined with the consumer's ProcessedEvent transaction so nothing commits twice.
    officer_id = body.get("officer_id")
    details = {"state": body["state"], "case_id": body["case_id"], "skill": body["skill"]}
    if officer_id:
        details |= {"decision": body.get("decision"), "override": body.get("override", False)}
    await append_audit(
        session,
        actor_type="officer" if officer_id else "system",
        actor_id=officer_id or "sovereign-agent",
        action=f"case.{body.get('officer_action') or 'decided'}"
        if officer_id
        else "a2a.task_updated",
        resource=body["case_id"] if officer_id else body["task_id"],
        outcome="allowed",
        details=details,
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
