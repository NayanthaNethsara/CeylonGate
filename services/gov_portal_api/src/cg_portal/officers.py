"""Officers hear about work that waits on them, even when they are not looking.

The sovereign agent emits `case.needs_officer` on `cg.cases` when a case reaches an officer; the
`portal-officers` consumer group puts it in the inbox of the officer who asked (when it is the
answer to their question) or of every active officer who decides that kind of case, and emails
them. Staff read the inbox at `GET /me/notifications`.
"""

import logging
from datetime import datetime
from typing import Any

from cg_common.ids import new_id
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.event_access import CASE_QUALIFIER
from cg_portal.models import RolePermission, Staff, StaffNotification

logger = logging.getLogger(__name__)

SKILL_LABEL = {"eta_application": "ETA application", "group_permit_request": "group safari request"}


async def _deciders(session: AsyncSession, skill: str) -> list[Staff]:
    qualifier = CASE_QUALIFIER.get(skill)
    roles = select(RolePermission.role).where(
        RolePermission.permission == "decide_case", RolePermission.qualifier == qualifier
    )
    return list(
        await session.scalars(select(Staff).where(Staff.role.in_(roles), Staff.status == "active"))
    )


def _text(data: dict[str, Any]) -> tuple[str, str]:
    label = SKILL_LABEL.get(data["skill"], data["skill"])
    who = data.get("partner_name") or "The applicant"
    if data["reason"] == "answered":
        return (
            f"Answer to your question: {label}",
            f"{who} answered the question you asked on case {data['case_id']}. "
            "It is back with you to decide.",
        )
    due = ""
    if data.get("sla_due_at"):
        due = f" Decide by {datetime.fromisoformat(data['sla_due_at']):%d %b %H:%M}."
    return f"New {label} to decide", f"{who} sent a {label} (case {data['case_id']}).{due}"


async def case_needs_officer(session: AsyncSession, event: dict[str, Any]) -> None:
    if event["type"] != "case.needs_officer":
        return
    data = event["data"]
    recipients: list[Staff] = []
    if data.get("asked_by"):
        asker = await session.get(Staff, data["asked_by"])
        if asker is not None and asker.status == "active":
            recipients = [asker]
    if not recipients:
        recipients = await _deciders(session, data["skill"])
    title, body = _text(data)
    for staff in recipients:
        session.add(
            StaffNotification(
                id=new_id("snt"),
                staff_id=staff.id,
                kind=data["reason"],
                title=title,
                body=body,
                case_id=data["case_id"],
                emailed_to=staff.email,
            )
        )
    logger.info("case %s: told %d officer(s)", data["case_id"], len(recipients))


async def inbox(session: AsyncSession, staff_id: str, limit: int = 30) -> list[dict[str, Any]]:
    rows = await session.scalars(
        select(StaffNotification)
        .where(StaffNotification.staff_id == staff_id)
        .order_by(StaffNotification.created_at.desc())
        .limit(limit)
    )
    return [
        {
            "id": row.id,
            "kind": row.kind,
            "title": row.title,
            "body": row.body,
            "case_id": row.case_id,
            "unread": row.unread,
            "created_at": row.created_at,
        }
        for row in rows
    ]


async def mark_read(session: AsyncSession, staff_id: str) -> None:
    await session.execute(
        update(StaffNotification)
        .where(StaffNotification.staff_id == staff_id, StaffNotification.unread.is_(True))
        .values(unread=False)
    )
    await session.commit()
