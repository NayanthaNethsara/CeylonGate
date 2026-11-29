import logging
from datetime import UTC, datetime
from typing import Any

from a2a.helpers.proto_helpers import new_data_part, new_message, new_task, new_text_part
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.context import ServerCallContext
from a2a.server.events.event_queue_v2 import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.server.tasks.task_store import TaskStore
from a2a.types import Artifact, Role, TaskState, TaskStatus
from cg_common.errors import CGError
from google.protobuf.json_format import MessageToDict

from cg_sovereign.cases import (
    ACCOMMODATION_FIELDS,
    InboundTask,
    answer_input,
    case_for_task,
    submit_eta,
    submit_group_permit,
)
from cg_sovereign.clients import gateway
from cg_sovereign.db import get_database
from cg_sovereign.models import Case

A2A_STATE = {
    "submitted": TaskState.TASK_STATE_SUBMITTED,
    "working": TaskState.TASK_STATE_WORKING,
    "awaiting_officer": TaskState.TASK_STATE_WORKING,
    "input_required": TaskState.TASK_STATE_INPUT_REQUIRED,
    "completed": TaskState.TASK_STATE_COMPLETED,
    "rejected": TaskState.TASK_STATE_REJECTED,
}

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


def input_request(case: Case) -> dict[str, Any] | None:
    if case.state != "input_required":
        return None
    if case.skill == "group_permit_request":
        return {"request": "accept_counter_offer", "start_time": case.request.get("offered_start")}
    if case.officer_question:
        return {"request": "officer_question", "question": case.officer_question}
    return {"request": "proof_of_accommodation", "fields": ACCOMMODATION_FIELDS}


def outcome_data(case: Case) -> dict[str, Any] | None:
    if case.state not in ("completed", "rejected"):
        return None
    if case.skill == "group_permit_request":
        return {
            "request_id": case.request.get("sandbox_request_id"),
            "status": case.state,
            "start_time": case.request.get("offered_start") or case.request.get("preferred_start"),
            "permit_nos": case.request.get("permit_nos", []),
        }
    return {
        "case_id": case.id,
        "travellers": [
            {
                "traveller": traveller["token"],
                "status": traveller.get("decision"),
                "eta_no": traveller.get("eta_no"),
                "valid_from": traveller.get("valid_from"),
                "valid_until": traveller.get("valid_until"),
                "outcome_jws": traveller.get("outcome_jws"),
            }
            for traveller in case.travellers
        ],
    }


def status_message(case: Case, task_id: str, context_id: str):
    parts = [new_text_part(status_text(case))]
    request = input_request(case)
    if request is not None:
        parts.append(new_data_part(request))
    return new_message(parts, role=Role.ROLE_AGENT, task_id=task_id, context_id=context_id)


async def notify_gateway(case: Case) -> None:
    await gateway(
        "POST",
        "/internal/a2a/updates",
        json={
            "task_id": case.a2a_task_id,
            "partner_id": case.partner_id,
            "skill": case.skill,
            "case_id": case.id,
            "state": PUBLIC_STATE[case.state],
            "status_message": status_text(case),
        },
    )


def _metadata(context: RequestContext) -> dict[str, Any]:
    message = context.message
    raw = MessageToDict(message.metadata) if message is not None and message.metadata else {}
    meta = raw.get("cg")
    if not isinstance(meta, dict) or not meta.get("partner_id"):
        raise CGError("UNAUTHENTICATED", "Requests must come through the CeylonGate gateway")
    return meta


def _data(context: RequestContext) -> dict[str, Any]:
    message = context.message
    for part in message.parts if message is not None else []:
        if part.HasField("data"):
            value = MessageToDict(part)["data"]
            if isinstance(value, dict):
                return value
    raise CGError("VALIDATION_ERROR", "Send the request as a data part")


class SovereignExecutor(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        task_id = context.task_id
        context_id = context.context_id
        assert task_id is not None and context_id is not None
        updater = TaskUpdater(event_queue, task_id, context_id)
        meta = _metadata(context)
        data = _data(context)
        async with get_database().session() as session:
            case = await case_for_task(session, task_id)
            if case is None:
                if context.current_task is None:
                    await event_queue.enqueue_event(
                        new_task(task_id, context_id, TaskState.TASK_STATE_SUBMITTED)
                    )
                inbound = InboundTask(task_id, context_id, meta)
                skill = data.get("skill") or meta.get("skill")
                if skill == "eta_application":
                    case = await submit_eta(session, inbound, data)
                elif skill == "group_permit_request":
                    case = await submit_group_permit(session, inbound, data)
                else:
                    raise CGError("VALIDATION_ERROR", f"Unknown skill {skill}")
            else:
                if case.partner_id != meta["partner_id"]:
                    raise CGError("FORBIDDEN", "Not your task")
                case = await answer_input(session, case, data)
        outcome = outcome_data(case)
        if outcome is not None:
            await updater.add_artifact([new_data_part(outcome)], name="outcome")
        await updater.update_status(
            A2A_STATE[case.state], message=status_message(case, task_id, context_id)
        )

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise CGError("CONFLICT", "Government tasks cannot be cancelled by the partner")


async def sync_task(store: TaskStore, case: Case) -> None:
    call_context = ServerCallContext()
    task = await store.get(case.a2a_task_id, call_context)
    if task is not None:
        status = TaskStatus(
            state=A2A_STATE[case.state],
            message=status_message(case, case.a2a_task_id, case.context_id),
        )
        status.timestamp.FromDatetime(datetime.now(UTC))
        task.status.CopyFrom(status)
        outcome = outcome_data(case)
        if outcome is not None:
            task.artifacts.append(
                Artifact(
                    artifact_id=f"outcome-{case.id}", name="outcome", parts=[new_data_part(outcome)]
                )
            )
        await store.save(task, call_context)
    try:
        await notify_gateway(case)
    except Exception as exc:
        logging.getLogger(__name__).warning("Gateway notification failed for %s: %s", case.id, exc)
