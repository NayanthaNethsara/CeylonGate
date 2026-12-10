"""Case updates for the gateway, written to the outbox in the same transaction as the change."""

from typing import Any

from cg_common.outbox import add_event
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sovereign.models import Case, OutboxEvent
from cg_sovereign.state import move

CASES_STREAM = "cg.cases"
CASE_NOTES_STREAM = "cg.case_notes"
COUNTER_OFFER_EXPIRED_NOTE = "Citizen did not answer, request closed."

PUBLIC_STATE = {
    "submitted": "submitted",
    "working": "working",
    "awaiting_officer": "working",
    "input_required": "input-required",
    "completed": "completed",
    "rejected": "rejected",
}


def status_text(case: Case) -> str:
    if case.state == "awaiting_officer":
        return (
            "With an immigration officer"
            if case.skill == "eta_application"
            else "With the Yala warden"
        )
    if case.state == "input_required":
        if case.skill == "group_permit_request":
            return f"The warden offers a {case.request.get('offered_start')} start. Do you accept?"
        if case.officer_question:
            return case.officer_question
        return "Please send proof of accommodation for the first night"
    if case.state == "completed":
        return "Decision made. Signed outcome attached."
    if case.state == "rejected":
        return "The request was refused."
    return "Checks in progress"


def publish_case_update(
    session: AsyncSession,
    case: Case,
    *,
    status_message: str | None = None,
    officer_id: str | None = None,
    officer_action: str | None = None,
) -> None:
    """Tell the gateway an officer moved the case, so it can update the partner or citizen.
    The officer who did it goes with it, so the audit chain records the decision under their
    name (`decided` or `asked`), not the agent's.

    Call before the commit that saves the change."""
    data: dict[str, object] = {
        "task_id": case.a2a_task_id,
        "partner_id": case.partner_id,
        "skill": case.skill,
        "case_id": case.id,
        "state": PUBLIC_STATE[case.state],
        "status_message": status_message or status_text(case),
    }
    if officer_id:
        data |= {
            "officer_id": officer_id,
            "officer_action": officer_action or "decided",
            "decision": case.decision,
            "override": bool(case.override),
        }
    add_event(
        session,
        OutboxEvent,
        stream=CASES_STREAM,
        type="case.updated",
        subject=case.a2a_task_id,
        data=data,
    )


def publish_officer_needed(session: AsyncSession, case: Case, asked_by: str | None = None) -> None:
    """Tell the portal a case now waits on an officer, so the officer hears about it even when
    they are not looking: the officer who asked, when an answer to their question came back,
    otherwise every officer who decides this kind of case. Call before the commit."""
    add_event(
        session,
        OutboxEvent,
        stream=CASES_STREAM,
        type="case.needs_officer",
        subject=case.id,
        data={
            "case_id": case.id,
            "skill": case.skill,
            "partner_name": case.partner_name,
            "reason": "answered" if asked_by else "new",
            "asked_by": asked_by,
            "sla_due_at": case.sla_due_at.isoformat() if case.sla_due_at else None,
            # A group safari goes to the wardens of the park it is for, not every park.
            "block": case.request.get("block") if case.skill == "group_permit_request" else None,
        },
    )


async def handle_case_note(session: AsyncSession, event: dict[str, Any]) -> None:
    """Close an unanswered counter-offer case on the sovereign side and notify the gateway."""
    if event["type"] != "counter_offer.expired":
        return
    data = event["data"]
    case = await session.scalar(select(Case).where(Case.a2a_task_id == data["task_id"]))
    if case is None or case.state != "input_required":
        return
    expiry_note = str(data.get("note") or COUNTER_OFFER_EXPIRED_NOTE)
    move(session, case, "rejected", "citizen_timer", expiry_note)
    publish_case_update(session, case, status_message=expiry_note)
