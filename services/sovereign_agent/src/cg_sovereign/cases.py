from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from cg_common.errors import CGError
from cg_common.ids import new_id, user_ref
from cg_common.sealing import seal, unseal
from cg_common.signing import sign_claims
from cg_common.telemetry import current_trace_id
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sovereign.briefs import eta_brief, group_brief
from cg_sovereign.clients import (
    decide_group_request,
    gateway,
    traveller_records,
    wildlife_slots,
)
from cg_sovereign.events import publish_case_update, publish_officer_needed
from cg_sovereign.models import Case, PendingQuery
from cg_sovereign.policy import (
    TravellerFacts,
    accommodation_missing,
    evaluate_traveller,
    thresholds,
)
from cg_sovereign.state import move, note

OFFICER_SLA = timedelta(hours=4)
BRIEF_UNAVAILABLE = (
    "AI brief unavailable; decide from the rule flags. It is added when the model is back"
)


async def attach_brief(
    session: AsyncSession, case: Case, slots: list[dict[str, Any]] | None = None
) -> bool:
    """Ask the model for the officer's brief. The rules have already decided what needs an
    officer, so without a model the case goes on without a brief and gets one later."""
    if case.skill == "eta_application":
        travellers = case.travellers
        brief = await eta_brief(
            [
                {"label": traveller["label"], "flags": traveller["flags"]}
                for traveller in travellers
                if traveller.get("decision") is None
            ],
            {
                "arrival_date": case.request["arrival_date"],
                "departure_date": case.request["departure_date"],
                "purpose": case.request.get("purpose", "tourism"),
                "travellers": len(travellers),
                "accommodation_confirmed": not accommodation_missing(case.request),
            },
        )
    else:
        request = {key: case.request[key] for key in ("block", "date", "jeeps", "preferred_start")}
        if slots is None:
            slots = await wildlife_slots(request["date"], request["block"])
        brief = await group_brief(request, {"slots": slots})
    if brief is None:
        return False
    case.brief = brief.model_dump()
    case.recommendation = brief.recommendation
    return True


async def fill_missing_briefs(session: AsyncSession) -> list[str]:
    """Add briefs to cases that reached an officer while the model was down."""
    waiting = await session.scalars(select(Case).where(Case.state == "awaiting_officer"))
    filled = []
    for case in [case for case in waiting if not case.brief]:
        if not await attach_brief(session, case):
            break
        note(session, case, "ai", "AI brief added")
        filled.append(case.id)
    await session.commit()
    return filled


ACCOMMODATION_FIELDS = ["property_name", "booking_ref", "check_in", "check_out", "guest_count"]


class InboundTask:
    def __init__(self, task_id: str, context_id: str, meta: dict[str, Any]) -> None:
        self.task_id = task_id
        self.context_id = context_id
        self.partner_id = str(meta["partner_id"])
        self.partner_name = str(meta.get("partner_name", ""))
        self.consent_id = meta.get("consent_id")
        self.travellers = list(meta.get("travellers", []))


async def case_for_task(session: AsyncSession, task_id: str) -> Case | None:
    return await session.scalar(select(Case).where(Case.a2a_task_id == task_id))


def _doc(traveller: dict[str, Any]) -> str:
    return str(unseal(traveller["doc_sealed"]))


async def _facts(document_no: str) -> TravellerFacts:
    records = await traveller_records(document_no)
    record, history, watch = records["record"], records["history"], records["watchlist"]
    return TravellerFacts(
        passport_expiry=date.fromisoformat(record["passport_expiry"]),
        full_name=record["full_name"],
        previous_names=[
            (visit["name_on_record"], date.fromisoformat(visit["entry_date"])) for visit in history
        ],
        prior_overstay=any(not visit["compliant"] for visit in history),
        watchlisted=bool(watch["listed"]),
    )


async def _approve(case: Case, traveller: dict[str, Any], decided_by: str) -> None:
    arrival = date.fromisoformat(case.request["arrival_date"])
    valid_until = arrival + timedelta(days=30)
    document_no = _doc(traveller)
    eta = await gateway(
        "POST",
        "/internal/immigration/etas",
        json={
            "passport_no": document_no,
            "valid_from": arrival.isoformat(),
            "valid_until": valid_until.isoformat(),
            "case_id": case.id,
        },
    )
    issued_at = datetime.now(UTC)
    traveller.update(
        decision="approved",
        decided_by=decided_by,
        eta_no=eta["eta_no"],
        valid_from=arrival.isoformat(),
        valid_until=valid_until.isoformat(),
        outcome_jws=sign_claims(
            {
                "eta_no": eta["eta_no"],
                "status": "approved",
                "valid_from": arrival.isoformat(),
                "valid_until": valid_until.isoformat(),
                "traveller_ref": user_ref(document_no),
                "case_id": case.id,
                "issued_at": int(issued_at.timestamp()),
            }
        ),
    )


def _reject(case: Case, traveller: dict[str, Any], decided_by: str) -> None:
    traveller.update(
        decision="rejected",
        decided_by=decided_by,
        outcome_jws=sign_claims(
            {
                "eta_no": None,
                "status": "rejected",
                "traveller_ref": user_ref(_doc(traveller)),
                "case_id": case.id,
                "issued_at": int(datetime.now(UTC).timestamp()),
            }
        ),
    )


def _finish_if_decided(session: AsyncSession, case: Case, actor: str) -> bool:
    if any(traveller.get("decision") is None for traveller in case.travellers):
        return False
    approved = any(traveller["decision"] == "approved" for traveller in case.travellers)
    target = "completed" if approved else "rejected"
    move(session, case, target, actor, "Every traveller decided")
    return True


async def _evaluate_eta(session: AsyncSession, case: Case) -> None:
    limits = await thresholds(session)
    arrival = date.fromisoformat(case.request["arrival_date"])
    departure = date.fromisoformat(case.request["departure_date"])
    travellers = [dict(traveller) for traveller in case.travellers]
    for traveller in travellers:
        if traveller.get("decision") is not None:
            continue
        flags = evaluate_traveller(await _facts(_doc(traveller)), arrival, departure, limits)
        traveller["flags"] = [flag.as_dict() for flag in flags]
        if not flags:
            await _approve(case, traveller, "policy")
    case.travellers = travellers
    case.flags = [
        {"traveller": traveller["label"], **flag}
        for traveller in travellers
        for flag in traveller["flags"]
    ]
    if _finish_if_decided(session, case, "policy"):
        return
    flagged = [
        {"label": traveller["label"], "flags": traveller["flags"]}
        for traveller in travellers
        if traveller.get("decision") is None
    ]
    has_brief = await attach_brief(session, case)
    case.sla_due_at = datetime.now(UTC) + OFFICER_SLA
    approved = sum(1 for traveller in travellers if traveller.get("decision") == "approved")
    move(
        session,
        case,
        "awaiting_officer",
        "policy",
        f"{approved} approved by policy, {len(flagged)} flagged for an officer",
    )
    publish_officer_needed(session, case)
    if not has_brief:
        note(session, case, "ai", BRIEF_UNAVAILABLE)


def _parse_iso_date(value: Any, field: str) -> date:
    if not value:
        raise CGError("VALIDATION_ERROR", f"{field} is required")
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise CGError("VALIDATION_ERROR", f"{field} must be a valid YYYY-MM-DD date") from exc


async def submit_eta(session: AsyncSession, inbound: InboundTask, data: dict[str, Any]) -> Case:
    if not inbound.travellers:
        raise CGError("VALIDATION_ERROR", "An ETA application needs at least one traveller")
    arrival = _parse_iso_date(data.get("arrival_date"), "arrival_date")
    departure = _parse_iso_date(data.get("departure_date"), "departure_date")
    if departure < arrival:
        raise CGError("VALIDATION_ERROR", "departure_date must be on or after arrival_date")
    case = Case(
        id=new_id("case"),
        a2a_task_id=inbound.task_id,
        context_id=inbound.context_id,
        partner_id=inbound.partner_id,
        partner_name=inbound.partner_name,
        consent_id=inbound.consent_id,
        skill="eta_application",
        state="",
        request={
            "arrival_date": arrival.isoformat(),
            "departure_date": departure.isoformat(),
            "purpose": str(data.get("purpose", "tourism")),
            "accommodation": data.get("accommodation") or {},
        },
        travellers=[
            {
                "token": traveller["token"],
                "label": f"Traveller {index}",
                "doc_sealed": seal(traveller["document_no"]),
                "flags": [],
                "decision": None,
            }
            for index, traveller in enumerate(inbound.travellers, start=1)
        ],
        trace_id=current_trace_id(),
    )
    session.add(case)
    move(session, case, "submitted", "partner_agent", "Submitted by partner agent")
    move(session, case, "working", "policy", "Checks started")
    if accommodation_missing(case.request):
        session.add(
            PendingQuery(
                id=new_id("qry"),
                case_id=case.id,
                query_type="proof_of_accommodation",
                fields={"fields": ACCOMMODATION_FIELDS},
            )
        )
        move(session, case, "input_required", "policy", "Asked partner for accommodation")
    else:
        await _evaluate_eta(session, case)
    await session.commit()
    return case


async def submit_group_permit(
    session: AsyncSession, inbound: InboundTask, data: dict[str, Any]
) -> Case:
    block = str(data.get("block", "")).strip()
    if not block:
        raise CGError("VALIDATION_ERROR", "block is required")
    target_date = _parse_iso_date(data.get("date"), "date").isoformat()
    try:
        jeeps = int(data.get("jeeps", 0))
    except (TypeError, ValueError) as exc:
        raise CGError("VALIDATION_ERROR", "jeeps must be an integer between 1 and 40") from exc
    if jeeps < 1 or jeeps > 40:
        raise CGError("VALIDATION_ERROR", "jeeps must be between 1 and 40")
    preferred_start = str(data.get("preferred_start", "06:00"))
    request = {
        "block": block,
        "date": target_date,
        "jeeps": jeeps,
        "preferred_start": preferred_start,
    }
    slots = await wildlife_slots(target_date, block)
    created = await gateway(
        "POST",
        "/internal/wildlife/group-requests",
        json={
            "block_id": block,
            "date": target_date,
            "jeeps": jeeps,
            "start_time": preferred_start,
            "task_id": inbound.task_id,
        },
    )
    request["sandbox_request_id"] = created["request_id"]
    case = Case(
        id=new_id("case"),
        a2a_task_id=inbound.task_id,
        context_id=inbound.context_id,
        partner_id=inbound.partner_id,
        partner_name=inbound.partner_name,
        consent_id=inbound.consent_id,
        skill="group_permit_request",
        state="",
        request=request,
        sla_due_at=datetime.now(UTC) + OFFICER_SLA,
        trace_id=current_trace_id(),
    )
    session.add(case)
    move(session, case, "submitted", "partner_agent", "Submitted by partner agent")
    move(session, case, "working", "policy", "Checks started")
    move(session, case, "awaiting_officer", "policy", "Group permits always go to the warden")
    publish_officer_needed(session, case)
    if not await attach_brief(session, case, slots):
        note(session, case, "ai", BRIEF_UNAVAILABLE)
    await session.commit()
    return case


async def answer_input(session: AsyncSession, case: Case, data: dict[str, Any]) -> Case:
    if case.state != "input_required":
        raise CGError("CONFLICT", "This task is not waiting for input")
    if case.skill == "group_permit_request":
        accepted = bool(data.get("accept"))
        await decide_group_request(case, "accepted" if accepted else "rejected", "partner_agent")
        move(session, case, "working", "partner_agent", "Partner answered the counter-offer")
        if accepted:
            await _issue_group_permits(case)
            move(session, case, "completed", "partner_agent", "Partner accepted the new start time")
        else:
            move(session, case, "rejected", "partner_agent", "Partner declined the counter-offer")
        await session.commit()
        return case

    query = await session.scalar(
        select(PendingQuery).where(
            PendingQuery.case_id == case.id, PendingQuery.answered_at.is_(None)
        )
    )
    move(session, case, "working", "partner_agent", "Partner agent answered")
    if query is not None and query.query_type == "proof_of_accommodation":
        query.answer = data
        query.answered_at = datetime.now(UTC)
        case.request = {**case.request, "accommodation": data}
        await _evaluate_eta(session, case)
    else:
        case.request = {**case.request, "officer_answer": data}
        asked_by = None
        if query is not None:
            query.answer = data
            query.answered_at = datetime.now(UTC)
            asked_by = (query.fields or {}).get("asked_by")
        move(session, case, "awaiting_officer", "partner_agent", "Answer returned to the officer")
        publish_officer_needed(session, case, asked_by=asked_by)
    await session.commit()
    return case


async def officer_decide(
    session: AsyncSession,
    case: Case,
    decision: Literal["approve", "reject"],
    officer_id: str,
    note: str | None,
    tokens: list[str] | None = None,
) -> Case:
    if case.skill != "eta_application" or case.state != "awaiting_officer":
        raise CGError("CONFLICT", "This case is not waiting for an ETA decision")
    if case.recommendation and decision != case.recommendation and not note:
        raise CGError("VALIDATION_ERROR", "A note is required when you disagree with the advice")
    travellers = [dict(traveller) for traveller in case.travellers]
    selected = [
        traveller
        for traveller in travellers
        if traveller.get("decision") is None and (tokens is None or traveller["token"] in tokens)
    ]
    if not selected:
        raise CGError("VALIDATION_ERROR", "No undecided traveller matches this decision")
    for traveller in selected:
        if decision == "approve":
            await _approve(case, traveller, officer_id)
        else:
            _reject(case, traveller, officer_id)
    case.travellers = travellers
    officer_decisions = {
        "approve" if traveller["decision"] == "approved" else "reject"
        for traveller in travellers
        if traveller.get("decided_by") not in (None, "policy")
    }
    case.decision = next(iter(officer_decisions)) if len(officer_decisions) == 1 else "mixed"
    case.decided_by = officer_id
    case.decision_note = note
    case.override = case.recommendation is not None and any(
        choice != case.recommendation for choice in officer_decisions
    )
    _finish_if_decided(session, case, officer_id)
    publish_case_update(session, case, officer_id=officer_id)
    await session.commit()
    return case


async def officer_request_info(
    session: AsyncSession, case: Case, question: str, officer_id: str
) -> Case:
    if case.state != "awaiting_officer":
        raise CGError("CONFLICT", "This case is not waiting for an officer")
    case.officer_question = question
    session.add(
        PendingQuery(
            id=new_id("qry"),
            case_id=case.id,
            query_type="officer_question",
            fields={"question": question, "asked_by": officer_id},
        )
    )
    move(session, case, "input_required", officer_id, "Officer asked for more information")
    publish_case_update(session, case, officer_id=officer_id, officer_action="asked")
    await session.commit()
    return case


async def _issue_group_permits(case: Case) -> None:
    request_id = case.request["sandbox_request_id"]
    result = await gateway("GET", f"/internal/wildlife/group-requests/{request_id}")
    case.request = {**case.request, "permit_nos": result["permit_nos"]}


async def warden_decide(
    session: AsyncSession,
    case: Case,
    decision: Literal["approve", "counter_offer", "reject"],
    start_time: str | None,
    officer_id: str,
    note: str | None,
) -> Case:
    if case.skill != "group_permit_request" or case.state != "awaiting_officer":
        raise CGError("CONFLICT", "This case is not waiting for a warden decision")
    if case.recommendation and decision != case.recommendation and not (note and note.strip()):
        raise CGError("VALIDATION_ERROR", "A note is required when you disagree with the advice")
    status = {"approve": "approved", "counter_offer": "counter_offered", "reject": "rejected"}
    await decide_group_request(case, status[decision], officer_id, start_time)
    case.decision = decision
    case.decided_by = officer_id
    case.decision_note = note
    case.override = case.recommendation is not None and decision != case.recommendation
    case.request = {**case.request, "offered_start": start_time}
    if decision == "approve":
        await _issue_group_permits(case)
        move(session, case, "completed", officer_id, "Warden approved the group permit")
    elif decision == "counter_offer":
        move(session, case, "input_required", officer_id, f"Warden offered {start_time}")
    else:
        move(session, case, "rejected", officer_id, "Warden rejected the request")
    publish_case_update(session, case, officer_id=officer_id)
    await session.commit()
    return case
