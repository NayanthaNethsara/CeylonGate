from datetime import UTC, datetime
from typing import Any

from cg_common.errors import CGError
from cg_common.events import publish_event
from cg_common.parks import PARK_OFFICES, in_park, park_for_office
from fastapi import APIRouter
from pydantic import BaseModel

from cg_portal import clock
from cg_portal.access import CurrentStaff, officer, permissions_for
from cg_portal.clients import audit, gateway, sovereign
from cg_portal.db import Session
from cg_portal.models import Staff, TaskDone
from cg_portal.repositories import InboxRepository, StaffRepository

router = APIRouter(tags=["home"])


class TaskItem(BaseModel):
    id: str
    type: str
    title: str
    detail: str
    due_at: datetime | None
    link: str
    # Work that waits on a decision leaves the list when it is decided; only reminders can be
    # put away by hand.
    dismissible: bool = False


# Reminders an officer may mark done. Anything else is a decision someone still waits on.
DISMISSIBLE = {"closure_review", "policy_sent_back"}


class TeamMember(BaseModel):
    name: str
    role: str
    office: str


class Stat(BaseModel):
    """One figure on the officer's home page; the app labels it by key."""

    key: str
    value: int
    problem: bool = False


class Summary(BaseModel):
    team: list[TeamMember]
    open_tasks: int
    # The figures that matter for this officer's work, first the work waiting on them.
    stats: list[Stat]
    notices: list[str]


def _due_key(item: TaskItem) -> datetime:
    if item.due_at is None:
        return datetime.max.replace(tzinfo=UTC)
    return item.due_at if item.due_at.tzinfo else item.due_at.replace(tzinfo=UTC)


async def _closures(park: str) -> list[dict[str, Any]]:
    blocks = await gateway("GET", f"/internal/wildlife/parks/{park}/status")
    return [block for block in blocks if block["status"] == "closed" or block["closed_to"]]


async def tasks_for(session: Session, staff: Staff) -> list[TaskItem]:
    """The work waiting on this officer, read live from where it lives: what their role's
    permissions let them decide, and reminders they have not put away."""
    repo = InboxRepository(session)
    grants = {row.permission: row for row in await permissions_for(session, staff)}
    decides = grants["decide_case"].qualifier if "decide_case" in grants else None
    items: list[TaskItem] = []
    if decides == "eta":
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
    park = park_for_office(staff.office_id) if decides == "permits" else None
    if park is not None:
        for case in await sovereign(
            "GET",
            "/internal/cases",
            params={"state": "awaiting_officer", "skill": "group_permit_request"},
        ):
            if not in_park(case.get("block"), park):
                continue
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
        refunds = [
            refund
            for refund in await gateway(
                "GET", "/internal/wildlife/refunds", params={"status": "pending"}
            )
            if in_park(refund.get("block_id"), park)
        ]
        if refunds:
            items.append(
                TaskItem(
                    id=f"refunds-{park}",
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
        for block in await _closures(park):
            if block["closed_to"]:
                items.append(
                    TaskItem(
                        id=f"closure-{block['block_id']}-{block['closed_to']}",
                        type="closure_review",
                        title=(
                            f"{block['name']} closure ends {block['closed_to']}: "
                            "confirm reopening or extend"
                        ),
                        detail="Reminder set when the closure was published",
                        due_at=datetime.fromisoformat(f"{block['closed_to']}T09:00:00+05:30"),
                        link="/staff/updates",
                    )
                )
    if "approve_capacity" in grants:
        for suggestion in await repo.list_suggestions(status="open"):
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
    if "approve_policy_change" in grants:
        for change in await repo.list_pending_policy_changes(exclude_proposer_id=staff.id):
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
    if "manage_partners" in grants:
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
    if "propose_policy_change" in grants:
        for change in await repo.list_sent_back_policy_changes(staff.id):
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
    done = await repo.list_done_task_ids()
    for item in items:
        item.dismissible = item.type in DISMISSIBLE
    return sorted(
        (item for item in items if not (item.dismissible and item.id in done)), key=_due_key
    )


@router.get("/tasks", response_model=list[TaskItem])
async def my_tasks(staff: CurrentStaff, session: Session) -> list[TaskItem]:
    return await tasks_for(session, staff)


@router.post("/tasks/{task_id}/done", response_model=list[TaskItem])
async def mark_done(task_id: str, staff: CurrentStaff, session: Session) -> list[TaskItem]:
    task = next((item for item in await tasks_for(session, staff) if item.id == task_id), None)
    if task is None:
        raise CGError("NOT_FOUND", "This task is not in your inbox")
    if not task.dismissible:
        raise CGError("CONFLICT", "This leaves your list when it is decided")
    repo = InboxRepository(session)
    repo.add_task_done(TaskDone(id=task.id, type=task.type, done_by=staff.id))
    await repo.commit()
    await audit(officer(staff), "task.done", task.id, {"type": task.type})
    await publish_event("task.done", {"task_id": task.id, "type": task.type, "by": staff.id})
    return await tasks_for(session, staff)


async def _active_closures(staff: Staff) -> int:
    """Closed blocks in the officer's park; head office staff see every park."""
    park = park_for_office(staff.office_id)
    if park is not None:
        parks = [park]
    elif staff.department_id == "wildlife":
        parks = list(PARK_OFFICES)
    else:
        return 0
    closed = 0
    for name in parks:
        closed += sum(1 for block in await _closures(name) if block["status"] == "closed")
    return closed


async def _bookings_today(service: str, park: str | None = None) -> int:
    """Bookings made today for the service; a park officer counts only their own park."""
    bookings = await gateway("GET", "/internal/bookings", params={"limit": 200})
    today = clock.today().isoformat()
    return sum(
        1
        for booking in bookings
        if booking["created_at"].startswith(today)
        and booking["service"] == service
        and (park is None or in_park(booking["target"], park))
    )


async def _stats(session: Session, staff: Staff, open_tasks: int) -> list[Stat]:
    """Figures chosen by what the officer's permissions let them do."""
    grants = {row.permission: row for row in await permissions_for(session, staff)}
    decides = grants["decide_case"].qualifier if "decide_case" in grants else None
    repo = InboxRepository(session)
    stats = [Stat(key="tasks_waiting", value=open_tasks, problem=open_tasks > 0)]
    if staff.department_id == "wildlife" and "publish_field_update" in grants:
        park = park_for_office(staff.office_id)
        closures = await _active_closures(staff)
        stats += [
            Stat(key="bookings_today", value=await _bookings_today("wildlife", park)),
            Stat(key="active_closures", value=closures, problem=closures > 0),
        ]
        if park is not None:
            refunds = await gateway(
                "GET", "/internal/wildlife/refunds", params={"status": "pending"}
            )
            pending = sum(1 for refund in refunds if in_park(refund.get("block_id"), park))
            stats.append(Stat(key="refunds_pending", value=pending, problem=pending > 0))
    elif staff.department_id == "railways" and "publish_field_update" in grants:
        railways = await gateway("GET", "/internal/railways/summary")
        disrupted = int(railways.get("delayed_runs", 0)) + int(railways.get("cancelled_runs", 0))
        stats += [
            Stat(key="bookings_today", value=await _bookings_today("railways")),
            Stat(key="runs_disrupted_today", value=disrupted, problem=disrupted > 0),
        ]
        if "approve_capacity" in grants:
            stats.append(
                Stat(
                    key="capacity_suggestions",
                    value=len(await repo.list_suggestions(status="open")),
                )
            )
    elif decides == "eta" or staff.department_id == "immigration":
        cases = await sovereign("GET", "/internal/stats")
        stats += [
            Stat(key="cases_waiting", value=cases["awaiting_officer"]),
            Stat(key="decided_by_policy", value=cases["auto_approved_today"]),
            Stat(
                key="cases_overdue", value=cases["sla_breached"], problem=cases["sla_breached"] > 0
            ),
        ]
    if "manage_partners" in grants:
        applications = await gateway("GET", "/internal/applications", params={"status": "pending"})
        stats.append(Stat(key="partner_applications", value=len(applications)))
    if "approve_policy_change" in grants or "propose_policy_change" in grants:
        stats.append(
            Stat(key="policy_changes", value=len(await repo.list_pending_policy_changes()))
        )
    return stats[:4]


@router.get("/home/summary", response_model=Summary)
async def summary(staff: CurrentStaff, session: Session) -> Summary:
    tasks = await tasks_for(session, staff)
    notices = [
        f"Proposed: {change.key} → {change.new_value.get('v')} "
        f"from {change.effective_from.isoformat()}"
        for change in await InboxRepository(session).list_pending_policy_changes()
    ]
    team = await StaffRepository(session).list_active_team_with_offices(
        staff.department_id, exclude_staff_id=staff.id
    )
    return Summary(
        team=[
            TeamMember(name=member.name, role=member.role, office=office) for member, office in team
        ],
        open_tasks=len(tasks),
        stats=await _stats(session, staff, len(tasks)),
        notices=notices,
    )
