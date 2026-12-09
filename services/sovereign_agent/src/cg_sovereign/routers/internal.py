import logging
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from cg_common.errors import CGError
from cg_common.policy import SNAPSHOT_KEY, PolicySnapshot, compare
from cg_common.sealing import unseal
from cg_common.web import ActingOfficer, internal_only
from fastapi import APIRouter
from pydantic import BaseModel, Field

from cg_sovereign.a2a_app import task_store
from cg_sovereign.a2a_bridge import sync_task
from cg_sovereign.cases import officer_decide, officer_request_info, warden_decide
from cg_sovereign.clients import traveller_records
from cg_sovereign.db import Session
from cg_sovereign.models import Case
from cg_sovereign.policy import THRESHOLD_KEYS, thresholds
from cg_sovereign.repositories import CaseRepository

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[internal_only("portal")])


class CaseSummary(BaseModel):
    id: str
    a2a_task_id: str
    skill: str
    state: str
    partner_id: str
    partner_name: str
    travellers: int
    flagged: int
    first_flag: str | None
    recommendation: str | None
    override: bool | None
    sla_due_at: datetime | None
    sla_status: Literal["ok", "due_soon", "breached", "none"]
    created_at: datetime
    # When the case last changed state: for a case waiting on an officer, since when it waits.
    waiting_since: datetime
    # The park block of a group permit request, so each park's warden sees their own.
    block: str | None = None


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _sla_status(case: Case, now: datetime) -> Literal["ok", "due_soon", "breached", "none"]:
    if case.state != "awaiting_officer" or case.sla_due_at is None:
        return "none"
    due = _aware(case.sla_due_at)
    if due <= now:
        return "breached"
    if due <= now + timedelta(hours=1):
        return "due_soon"
    return "ok"


def _summary(case: Case, now: datetime | None = None) -> CaseSummary:
    current = now or datetime.now(UTC)
    flagged = [traveller for traveller in case.travellers if traveller.get("flags")]
    return CaseSummary(
        id=case.id,
        a2a_task_id=case.a2a_task_id,
        skill=case.skill,
        state=case.state,
        partner_id=case.partner_id,
        partner_name=case.partner_name,
        travellers=len(case.travellers),
        flagged=len(flagged),
        first_flag=case.flags[0]["rule_id"] if case.flags else None,
        recommendation=case.recommendation,
        override=case.override,
        sla_due_at=case.sla_due_at,
        sla_status=_sla_status(case, current),
        created_at=case.created_at,
        waiting_since=case.updated_at,
        block=case.request.get("block") if case.skill == "group_permit_request" else None,
    )


@router.get("/cases", response_model=list[CaseSummary])
async def list_cases(
    session: Session, state: str | None = None, skill: str | None = None, limit: int = 50
) -> list[CaseSummary]:
    rows = await CaseRepository(session).list_cases(state=state, skill=skill, limit=limit)
    return [_summary(case) for case in rows]


class TimelineEntry(BaseModel):
    ts: datetime
    from_state: str | None
    to_state: str
    actor: str
    note: str


class TravellerView(BaseModel):
    token: str
    label: str
    flags: list[dict[str, Any]]
    decision: str | None
    eta_no: str | None
    record: dict[str, Any]


class CaseDetail(BaseModel):
    summary: CaseSummary
    request: dict[str, Any]
    brief: dict[str, Any]
    decision: str | None
    decided_by: str | None
    decision_note: str | None
    override: bool | None
    officer_question: str | None
    trace_id: str | None
    timeline: list[TimelineEntry]
    travellers: list[TravellerView]


def _mask(document_no: str) -> str:
    return f"{document_no[:4]}••••{document_no[-2:]}"


async def _record(traveller: dict[str, Any]) -> dict[str, Any]:
    document_no = str(unseal(traveller["doc_sealed"]))
    records = await traveller_records(document_no)
    record, history = records["record"], records["history"]
    return {
        "name": record["full_name"],
        "nationality": record["nationality"],
        "passport": _mask(document_no),
        "passport_valid_until": record["passport_expiry"],
        "previous_records": [
            {
                "name": visit["name_on_record"],
                "entry_date": visit["entry_date"],
                "compliant": visit["compliant"],
            }
            for visit in history
        ],
    }


async def _detail(session: Session, case: Case) -> CaseDetail:
    events = await CaseRepository(session).list_events(case.id)
    travellers = [
        TravellerView(
            token=traveller["token"],
            label=traveller["label"],
            flags=traveller.get("flags", []),
            decision=traveller.get("decision"),
            eta_no=traveller.get("eta_no"),
            record=await _record(traveller),
        )
        for traveller in case.travellers
    ]
    return CaseDetail(
        summary=_summary(case),
        request={key: value for key, value in case.request.items() if key != "officer_answer"}
        | (
            {"partner_answer": case.request["officer_answer"]}
            if "officer_answer" in case.request
            else {}
        ),
        brief=case.brief,
        decision=case.decision,
        decided_by=case.decided_by,
        decision_note=case.decision_note,
        override=case.override,
        officer_question=case.officer_question,
        trace_id=case.trace_id,
        timeline=[TimelineEntry.model_validate(event, from_attributes=True) for event in events],
        travellers=travellers,
    )


@router.get("/cases/{case_id}", response_model=CaseDetail)
async def read_case(case_id: str, session: Session) -> CaseDetail:
    return await _detail(session, await CaseRepository(session).get_case(case_id))


class DecisionIn(BaseModel):
    decision: Literal["approve", "reject", "counter_offer"]
    note: str | None = None
    travellers: list[str] | None = None
    start_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")


@router.post("/cases/{case_id}/decision", response_model=CaseDetail)
async def decide(
    case_id: str, body: DecisionIn, officer: ActingOfficer, session: Session
) -> CaseDetail:
    case = await CaseRepository(session).get_case(case_id)
    if case.skill == "eta_application":
        if body.decision == "counter_offer":
            raise CGError("VALIDATION_ERROR", "ETA cases are approved or rejected")
        case = await officer_decide(
            session, case, body.decision, officer.id, body.note, body.travellers
        )
    else:
        if body.decision == "counter_offer" and not body.start_time:
            raise CGError("VALIDATION_ERROR", "A counter-offer needs a start time")
        case = await warden_decide(
            session, case, body.decision, body.start_time, officer.id, body.note
        )
    await sync_task(task_store(), case)
    return await _detail(session, case)


class RequestInfoIn(BaseModel):
    question: str = Field(min_length=5)


@router.post("/cases/{case_id}/request-info", response_model=CaseDetail)
async def request_info(
    case_id: str, body: RequestInfoIn, officer: ActingOfficer, session: Session
) -> CaseDetail:
    case = await officer_request_info(
        session, await CaseRepository(session).get_case(case_id), body.question, officer.id
    )
    await sync_task(task_store(), case)
    return await _detail(session, case)


class Stats(BaseModel):
    awaiting_officer: int
    auto_approved_today: int
    officer_decisions: int
    overrides: int
    sla_breached: int
    sla_due_soon: int


@router.get("/stats", response_model=Stats)
async def stats(session: Session) -> Stats:
    repo = CaseRepository(session)
    now = datetime.now(UTC)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    awaiting_cases = await repo.list_cases(state="awaiting_officer", limit=200)
    sla_breached = sum(1 for case in awaiting_cases if _sla_status(case, now) == "breached")
    sla_due_soon = sum(1 for case in awaiting_cases if _sla_status(case, now) == "due_soon")
    decided = await repo.count_decided()
    overrides = await repo.count_overrides()
    cases = await repo.list_cases_since(today)
    auto = sum(
        1
        for case in cases
        for traveller in case.travellers
        if traveller.get("decided_by") == "policy"
    )
    return Stats(
        awaiting_officer=len(awaiting_cases),
        auto_approved_today=auto,
        officer_decisions=decided,
        overrides=overrides,
        sla_breached=sla_breached,
        sla_due_soon=sla_due_soon,
    )


@router.get("/rules")
async def read_rules(session: Session) -> dict[str, int]:
    return await thresholds(session)


@router.put("/rules")
async def update_rules(body: PolicySnapshot, session: Session) -> dict[str, Any]:
    """Apply the portal's rule thresholds if the snapshot is newer than the one applied."""
    unknown = set(body.values) - set(THRESHOLD_KEYS)
    if unknown:
        raise CGError("VALIDATION_ERROR", f"Unknown rule thresholds: {', '.join(sorted(unknown))}")
    repo = CaseRepository(session)
    marker = await repo.get_rule_value(SNAPSHOT_KEY, lock=True)
    applied = int(marker.value.get("version", 0)) if marker else 0
    if compare(body.version, applied) == "same":
        await session.rollback()
        return {"version": body.version, "applied": False}
    for key, value in body.values.items():
        await repo.set_rule_value(key, {"v": int(value)})
    await repo.set_rule_value(SNAPSHOT_KEY, {"version": body.version, "change_id": body.change_id})
    await repo.commit()
    logger.info("Applied policy version %s (change %s)", body.version, body.change_id)
    return {"version": body.version, "applied": True}
