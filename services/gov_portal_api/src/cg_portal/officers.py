"""Officers hear about work that waits on them, even when they are not looking.

The sovereign agent emits `case.needs_officer` on `cg.cases` when a case reaches an officer; the
`portal-officers` consumer group puts it in the inbox of the officer who asked (when it is the
answer to their question and they can still decide it) or of every active officer who decides
that kind of case (for a group safari, the wardens of that park), and emails them. The gateway
emits `refund.requested` on `cg.tasks` when a permit holder asks for a closure refund; it goes
to the wardens of the permit's park. Staff read the inbox at `GET /me/notifications`; each item
links to the screen where the work is done.
"""

import logging
from datetime import datetime
from typing import Any

from cg_common.ids import new_id
from cg_common.parks import BLOCK_PATTERN, block_label, park_office
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.event_access import CASE_QUALIFIER
from cg_portal.models import RolePermission, Staff, StaffNotification

logger = logging.getLogger(__name__)

SKILL_LABEL = {"eta_application": "ETA application", "group_permit_request": "group safari request"}


async def deciders(session: AsyncSession, skill: str, block: str | None = None) -> list[Staff]:
    """Active officers who decide this kind of case; for a park block, only the wardens of the
    office that runs that park."""
    qualifier = CASE_QUALIFIER.get(skill)
    roles = select(RolePermission.role).where(
        RolePermission.permission == "decide_case", RolePermission.qualifier == qualifier
    )
    query = select(Staff).where(Staff.role.in_(roles), Staff.status == "active")
    if block and BLOCK_PATTERN.fullmatch(block):
        query = query.where(Staff.office_id == park_office(block))
    return list(await session.scalars(query))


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
    able = await deciders(session, data["skill"], data.get("block"))
    # The officer who asked hears the answer, unless they moved or left and can no longer
    # decide it; then it goes to everyone who can.
    recipients = [staff for staff in able if staff.id == data.get("asked_by")] or able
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


async def refund_needs_warden(session: AsyncSession, data: dict[str, Any]) -> None:
    """A permit holder asked for a closure refund: put it in the inbox of the wardens of the
    permit's park. The warden approves or rejects it in My work."""
    block = data.get("block_id")
    recipients = await deciders(session, "group_permit_request", block) if block else []
    where = block_label(block) if block and BLOCK_PATTERN.fullmatch(block) else "a closed block"
    who = "A partner" if data.get("channel") == "partner" else "A citizen"
    reason = f" Reason: {data['reason']}." if data.get("reason") else ""
    for staff in recipients:
        session.add(
            StaffNotification(
                id=new_id("snt"),
                staff_id=staff.id,
                kind="refund_requested",
                title="Closure refund to decide",
                body=f"{who} asked for a refund on permit {data['permit_no']} ({where}).{reason}",
                emailed_to=staff.email,
            )
        )
    logger.info("refund %s: told %d warden(s)", data["refund_id"], len(recipients))


# Where each kind of inbox item is acted on. Escalations go to admins, who watch rather than
# decide, and counter updates are for answering the citizen; they link nowhere.
_CASE_KINDS = {"new", "answered", "overdue"}


def _link(row: StaffNotification) -> str | None:
    if row.kind in _CASE_KINDS and row.case_id:
        return f"/staff/workbench?case={row.case_id}"
    if row.kind == "refund_requested":
        return "/staff#refunds"
    return None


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
            "link": _link(row),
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
