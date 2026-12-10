import logging
from typing import Any

from cg_common.errors import CGError
from cg_common.jobs import Job
from cg_common.outbox import relay_job
from cg_common.streams import Consumer
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.citizen_ai import handle_a2a_async_update, handle_refund_decided
from cg_portal.citizen_ai.background import (
    lift_disruption,
    prepare_disruption,
    tell_booking_notice,
)
from cg_portal.citizen_ai.notifications import NOTIFY_STREAM, deliver
from cg_portal.db import get_database
from cg_portal.demand import scan
from cg_portal.models import OutboxEvent, ProcessedEvent
from cg_portal.officers import case_needs_officer, refund_needs_warden
from cg_portal.policies import apply_due_changes, push_values
from cg_portal.retention import purge
from cg_portal.timers import run_timers

logger = logging.getLogger(__name__)
DEMAND_INTERVAL_SECONDS = 30
TASKS_STREAM = "cg.tasks"
CASES_STREAM = "cg.cases"
POLICY_INTERVAL_SECONDS = 60
RETENTION_INTERVAL_SECONDS = 3600
TIMERS_INTERVAL_SECONDS = 300


async def scan_demand(session: AsyncSession) -> None:
    try:
        await scan(session)
    except CGError as error:
        logger.warning("demand job skipped: %s", error.message)


async def apply_policies(session: AsyncSession) -> None:
    """Apply approved changes that are due, then re-push every value so an enforcer that
    missed a push catches up within a minute."""
    try:
        await apply_due_changes(session)
        await push_values(session)
    except CGError as error:
        logger.warning("policies job skipped: %s", error.message)


async def purge_expired(session: AsyncSession) -> None:
    counts = await purge(session)
    if any(counts.values()):
        logger.info("retention: deleted %s", counts)


async def check_timers(session: AsyncSession) -> None:
    try:
        counts = await run_timers(session)
    except CGError as error:
        logger.warning("timers job skipped: %s", error.message)
        return
    if any(counts.values()):
        logger.info("timers: %s", counts)


JOBS = (
    Job("portal.demand", DEMAND_INTERVAL_SECONDS, scan_demand),
    Job("portal.policies", POLICY_INTERVAL_SECONDS, apply_policies),
    Job("portal.retention", RETENTION_INTERVAL_SECONDS, purge_expired),
    Job("portal.timers", TIMERS_INTERVAL_SECONDS, check_timers),
    relay_job("portal.outbox", OutboxEvent, "gov-portal-api"),
)


async def citizen_task_update(session: AsyncSession, event: dict[str, Any]) -> None:
    """Someone in government moved a citizen's request: update it, note it in their chat, and
    email them."""
    data = event["data"]
    if event["type"] == "booking.disrupted":
        if data.get("action") in ("delay_run", "retime_train"):
            await tell_booking_notice(session, data)
        else:
            await prepare_disruption(session, data)
        return
    if event["type"] == "booking.restored":
        await lift_disruption(session, data)
        return
    if event["type"] == "refund.requested":
        await refund_needs_warden(session, data)
        return
    if event["type"] == "refund.decided":
        await handle_refund_decided(
            data["user_ref"],
            data["refund_id"],
            data["permit_no"],
            data["status"],
            note=data.get("note"),
            session=session,
        )
        return
    await handle_a2a_async_update(
        data["user_ref"],
        data["task_id"],
        data["skill"],
        data["case_id"],
        data["state"],
        data.get("status_message"),
        session=session,
    )


def consumers() -> tuple[Consumer, ...]:
    """Built per process: a consumer's name identifies the process in its group."""
    return (
        Consumer(
            group="portal-tasks",
            stream=TASKS_STREAM,
            handler=citizen_task_update,
            database=get_database,
            processed=ProcessedEvent,
        ),
        Consumer(
            group="portal-officers",
            stream=CASES_STREAM,
            handler=case_needs_officer,
            database=get_database,
            processed=ProcessedEvent,
        ),
        Consumer(
            group="portal-notifier",
            stream=NOTIFY_STREAM,
            handler=deliver,
            database=get_database,
            processed=ProcessedEvent,
        ),
    )
