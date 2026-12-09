"""Case updates for the gateway, written to the outbox in the same transaction as the change."""

from cg_common.outbox import add_event
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sovereign.models import Case, OutboxEvent

CASES_STREAM = "cg.cases"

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


def publish_case_update(session: AsyncSession, case: Case) -> None:
    """Tell the gateway an officer moved the case, so it can update the partner or citizen.

    Call before the commit that saves the change."""
    add_event(
        session,
        OutboxEvent,
        stream=CASES_STREAM,
        type="case.updated",
        subject=case.a2a_task_id,
        data={
            "task_id": case.a2a_task_id,
            "partner_id": case.partner_id,
            "skill": case.skill,
            "case_id": case.id,
            "state": PUBLIC_STATE[case.state],
            "status_message": status_text(case),
        },
    )
