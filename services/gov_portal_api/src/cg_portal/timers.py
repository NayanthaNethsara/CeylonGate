"""Timers on work that waits: the `portal.timers` job runs them every few minutes.

- A request waiting on a citizen gets one reminder after `timers.reminder_days` (3), by email,
  SMS and a chat note, and closes as `expired` after `timers.expiry_days` (7), withdrawing its
  choices. The clock starts at the request's last change. Expiry only closes the citizen's
  request in the portal; it never answers for them.
- A case waiting on an officer for `timers.escalation_working_days` (2) working days of the
  office calendar goes into the inbox of the department's admins, once, and back to the
  deciders as overdue.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from cg_common.ids import new_id
from cg_common.outbox import add_event
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.citizen_ai.notifications import add_notification
from cg_portal.citizen_ai.requests import (
    GROUP_PERMIT,
    post_chat_note,
    timer_note,
    withdraw_choices,
)
from cg_portal.clients import sovereign
from cg_portal.event_access import CASE_QUALIFIER
from cg_portal.models import CitizenTask, OutboxEvent, Staff, StaffNotification, utcnow
from cg_portal.office_calendar import working_days_between
from cg_portal.officers import SKILL_LABEL, deciders
from cg_portal.policies import read_value

logger = logging.getLogger(__name__)

DEPARTMENT_FOR = {"eta": "immigration", "permits": "wildlife"}
CASE_NOTES_STREAM = "cg.case_notes"
COUNTER_OFFER_EXPIRED_NOTE = "Citizen did not answer, request closed."


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


async def remind_and_expire(session: AsyncSession, now: datetime) -> dict[str, int]:
    remind_after = timedelta(days=float(await read_value(session, "timers.reminder_days")))
    expire_after = timedelta(days=float(await read_value(session, "timers.expiry_days")))
    waiting = list(
        await session.scalars(
            select(CitizenTask).where(
                CitizenTask.waiting_on == "citizen", CitizenTask.closed_at.is_(None)
            )
        )
    )
    counts = {"reminded": 0, "expired": 0}
    notes: list[tuple[CitizenTask, str]] = []
    for task in waiting:
        since = _aware(task.updated_at)
        detail = dict(task.detail or {})
        if now - since >= expire_after:
            await withdraw_choices(session, detail.pop("choices", []))
            task.state = "expired"
            task.waiting_on = "none"
            task.closed_at = now
            task.unread = True
            task.detail = detail
            text = timer_note(task, "expired")
            add_notification(
                session,
                task.user_ref,
                "request.expired",
                "Request closed",
                text,
                ref_id=task.external_ref,
            )
            if task.kind == GROUP_PERMIT:
                add_event(
                    session,
                    OutboxEvent,
                    stream=CASE_NOTES_STREAM,
                    type="counter_offer.expired",
                    subject=task.external_ref,
                    data={"task_id": task.external_ref, "note": COUNTER_OFFER_EXPIRED_NOTE},
                )
            notes.append((task, text))
            counts["expired"] += 1
        elif now - since >= remind_after and not detail.get("reminded_at"):
            until = (since + expire_after).date().isoformat()
            task.detail = {**detail, "reminded_at": now.isoformat()}
            text = timer_note(task, "reminder", until)
            add_notification(
                session,
                task.user_ref,
                "request.reminder",
                "Waiting for your answer",
                text,
                ref_id=task.external_ref,
                sms=text,
            )
            notes.append((task, text))
            counts["reminded"] += 1
    await session.commit()
    for task, text in notes:
        await post_chat_note(task, text)
    return counts


async def escalate(session: AsyncSession, now: datetime) -> int:
    after = int(await read_value(session, "timers.escalation_working_days"))
    cases = await sovereign("GET", "/internal/cases", params={"state": "awaiting_officer"})
    escalated = 0
    for case in cases if isinstance(cases, list) else []:
        since = datetime.fromisoformat(str(case["waiting_since"]))
        days = working_days_between(_aware(since), now)
        if days < after:
            continue
        done = await session.scalar(
            select(StaffNotification.id).where(
                StaffNotification.case_id == case["id"],
                StaffNotification.kind.in_(("escalated", "overdue")),
            )
        )
        if done is not None:
            continue
        await _escalate(session, case, days)
        escalated += 1
    await session.commit()
    return escalated


async def _escalate(session: AsyncSession, case: dict[str, Any], days: int) -> None:
    department = DEPARTMENT_FOR.get(CASE_QUALIFIER.get(case["skill"], ""), "")
    admins = list(
        await session.scalars(
            select(Staff).where(
                Staff.role == "dept_admin",
                Staff.department_id == department,
                Staff.status == "active",
            )
        )
    )
    label = SKILL_LABEL.get(case["skill"], case["skill"])
    body = (
        f"{case['partner_name'] or 'An applicant'}'s {label} (case {case['id']}) has waited "
        f"{days} working days for an officer."
    )
    for staff, kind, title in [
        *((admin, "escalated", f"Overdue {label}") for admin in admins),
        *(
            (officer, "overdue", f"Overdue: {label}")
            for officer in await deciders(session, case["skill"], case.get("block"))
        ),
    ]:
        session.add(
            StaffNotification(
                id=new_id("snt"),
                staff_id=staff.id,
                kind=kind,
                title=title,
                body=body,
                case_id=case["id"],
                emailed_to=staff.email,
            )
        )
    if not admins:
        logger.warning("no active admin to escalate case %s to", case["id"])


async def run_timers(session: AsyncSession, now: datetime | None = None) -> dict[str, int]:
    moment = now or utcnow()
    counts = await remind_and_expire(session, moment)
    counts["escalated"] = await escalate(session, moment)
    return counts
