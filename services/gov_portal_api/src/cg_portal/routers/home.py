from datetime import UTC, date, datetime
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from cg_portal.access import CurrentStaff
from cg_portal.clients import gateway, sovereign
from cg_portal.db import Session
from cg_portal.models import PolicyChange, Staff, Suggestion

router = APIRouter(tags=["home"])


class TaskItem(BaseModel):
    id: str
    type: str
    title: str
    detail: str
    due_at: datetime | None
    link: str


class Summary(BaseModel):
    open_tasks: int
    decided_by_policy_today: int
    active_closures: int
    bookings_today: int
    notices: list[str]


def _due_key(item: TaskItem) -> datetime:
    if item.due_at is None:
        return datetime.max.replace(tzinfo=UTC)
    return item.due_at if item.due_at.tzinfo else item.due_at.replace(tzinfo=UTC)


async def _closures() -> list[dict[str, Any]]:
    blocks = await gateway("GET", "/internal/wildlife/parks/yala/status")
    return [block for block in blocks if block["status"] == "closed" or block["closed_to"]]


async def tasks_for(session: Session, staff: Staff) -> list[TaskItem]:
    items: list[TaskItem] = []
    if staff.role == "immigration_officer":
        for case in await sovereign(
            "GET",
            "/internal/cases",
            params={"state": "awaiting_officer", "skill": "eta_application"},
        ):
            items.append(
                TaskItem(
                    id=case["id"],
                    type="eta_case",
                    title=(
                        f"ETA: {case['partner_name']} · "
                        f"{case['flagged']} of {case['travellers']} travellers"
                    ),
                    detail=f"Flagged by {case['first_flag']} · advice: {case['recommendation']}",
                    due_at=case["sla_due_at"],
                    link=f"/staff/workbench?case={case['id']}",
                )
            )
    if staff.role == "warden":
        for case in await sovereign(
            "GET",
            "/internal/cases",
            params={"state": "awaiting_officer", "skill": "group_permit_request"},
        ):
            items.append(
                TaskItem(
                    id=case["id"],
                    type="group_permit",
                    title=f"Group permit request from {case['partner_name']}",
                    detail=f"Delegated task · advice: {case['recommendation']}",
                    due_at=case["sla_due_at"],
                    link=f"/staff/workbench?case={case['id']}",
                )
            )
        refunds = await gateway("GET", "/internal/wildlife/refunds", params={"status": "pending"})
        if refunds:
            items.append(
                TaskItem(
                    id="refunds",
                    type="closure_refund",
                    title=(
                        f"Refunds after a closure: {len(refunds)} permit holders "
                        "declined the alternative"
                    ),
                    detail="Policy allows a full refund · approve all in one step",
                    due_at=None,
                    link="/staff#refunds",
                )
            )
        for block in await _closures():
            if block["closed_to"]:
                items.append(
                    TaskItem(
                        id=f"closure-{block['block_id']}",
                        type="closure_review",
                        title=(
                            f"{block['name']} closure ends {block['closed_to']}: "
                            "confirm reopening or extend"
                        ),
                        detail="Reminder set when the closure was published",
                        due_at=datetime.fromisoformat(f"{block['closed_to']}T09:00:00+05:30"),
                        link="/staff/command",
                    )
                )
    if staff.role == "railways_supervisor":
        for suggestion in await session.scalars(
            select(Suggestion).where(Suggestion.status == "open").order_by(Suggestion.created_at)
        ):
            items.append(
                TaskItem(
                    id=suggestion.id,
                    type="capacity_suggestion",
                    title=(
                        f"Capacity: {suggestion.target} is "
                        f"{int(suggestion.evidence['load_factor'] * 100)}% full"
                    ),
                    detail=suggestion.ai_text,
                    due_at=None,
                    link="/staff/capacity",
                )
            )
    if staff.role == "platform_admin":
        for change in await session.scalars(
            select(PolicyChange).where(
                PolicyChange.status == "pending", PolicyChange.proposed_by != staff.id
            )
        ):
            items.append(
                TaskItem(
                    id=change.id,
                    type="policy_approval",
                    title=f"Policy change waiting for you: {change.key}",
                    detail=change.reason,
                    due_at=None,
                    link="/admin/policies",
                )
            )
        for application in await gateway(
            "GET", "/internal/applications", params={"status": "pending"}
        ):
            items.append(
                TaskItem(
                    id=application["id"],
                    type="partner_application",
                    title=f"Partner application: {application['partner_name']}",
                    detail=", ".join(application["requested_scopes"]),
                    due_at=None,
                    link="/admin/partners",
                )
            )
    if staff.role == "dept_admin":
        for change in await session.scalars(
            select(PolicyChange).where(
                PolicyChange.proposed_by == staff.id, PolicyChange.status == "sent_back"
            )
        ):
            items.append(
                TaskItem(
                    id=change.id,
                    type="policy_sent_back",
                    title=f"Your policy change was sent back: {change.key}",
                    detail=change.reason,
                    due_at=None,
                    link="/admin/policies",
                )
            )
    return sorted(items, key=_due_key)


@router.get("/tasks", response_model=list[TaskItem])
async def my_tasks(staff: CurrentStaff, session: Session) -> list[TaskItem]:
    return await tasks_for(session, staff)


@router.get("/home/summary", response_model=Summary)
async def summary(staff: CurrentStaff, session: Session) -> Summary:
    tasks = await tasks_for(session, staff)
    stats = await sovereign("GET", "/internal/stats")
    bookings = await gateway("GET", "/internal/bookings", params={"limit": 200})
    today = date.today().isoformat()
    service = {"warden": "wildlife", "railways_supervisor": "railways"}.get(staff.role)
    bookings_today = sum(
        1
        for booking in bookings
        if booking["created_at"].startswith(today)
        and (service is None or booking["service"] == service)
    )
    notices = [
        f"Proposed: {change.key} → {change.new_value.get('v')} "
        f"from {change.effective_from.isoformat()}"
        for change in await session.scalars(
            select(PolicyChange).where(PolicyChange.status == "pending")
        )
    ]
    return Summary(
        open_tasks=len(tasks),
        decided_by_policy_today=stats["auto_approved_today"],
        active_closures=sum(1 for block in await _closures() if block["status"] == "closed"),
        bookings_today=bookings_today,
        notices=notices,
    )
