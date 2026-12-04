from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from cg_common.errors import CGError
from cg_common.sealing import unseal
from cg_common.web import InternalOnly
from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from cg_sovereign.a2a_app import task_store
from cg_sovereign.a2a_bridge import sync_task
from cg_sovereign.cases import load_case, officer_decide, officer_request_info, warden_decide
from cg_sovereign.clients import sandbox
from cg_sovereign.db import Session
from cg_sovereign.models import Case, CaseEvent, RuleValue
from cg_sovereign.policy import THRESHOLD_KEYS, thresholds

router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[InternalOnly])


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
    )


@router.get("/cases", response_model=list[CaseSummary])
async def list_cases(
    session: Session, state: str | None = None, skill: str | None = None, limit: int = 50
) -> list[CaseSummary]:
    query = select(Case).order_by(Case.sla_due_at.is_(None), Case.sla_due_at, Case.created_at)
    if state:
        query = query.where(Case.state == state)
    if skill:
        query = query.where(Case.skill == skill)
    return [_summary(case) for case in await session.scalars(query.limit(min(limit, 200)))]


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
    record = await sandbox("GET", f"/immigration/travellers/{document_no}")
    history = await sandbox("GET", f"/immigration/history/{document_no}")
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
    events = await session.scalars(
        select(CaseEvent).where(CaseEvent.case_id == case.id).order_by(CaseEvent.id)
    )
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
    return await _detail(session, await load_case(session, case_id))


class DecisionIn(BaseModel):
    decision: Literal["approve", "reject", "counter_offer"]
    officer_id: str
    note: str | None = None
    travellers: list[str] | None = None
    start_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")


@router.post("/cases/{case_id}/decision", response_model=CaseDetail)
async def decide(case_id: str, body: DecisionIn, session: Session) -> CaseDetail:
    case = await load_case(session, case_id)
    if case.skill == "eta_application":
        if body.decision == "counter_offer":
            raise CGError("VALIDATION_ERROR", "ETA cases are approved or rejected")
        case = await officer_decide(
            session, case, body.decision, body.officer_id, body.note, body.travellers
        )
    else:
        if body.decision == "counter_offer" and not body.start_time:
            raise CGError("VALIDATION_ERROR", "A counter-offer needs a start time")
        case = await warden_decide(
            session, case, body.decision, body.start_time, body.officer_id, body.note
        )
    await sync_task(task_store(), case)
    return await _detail(session, case)


class RequestInfoIn(BaseModel):
    question: str = Field(min_length=5)
    officer_id: str


@router.post("/cases/{case_id}/request-info", response_model=CaseDetail)
async def request_info(case_id: str, body: RequestInfoIn, session: Session) -> CaseDetail:
    case = await officer_request_info(
        session, await load_case(session, case_id), body.question, body.officer_id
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
    now = datetime.now(UTC)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    awaiting_cases = list(
        await session.scalars(select(Case).where(Case.state == "awaiting_officer"))
    )
    sla_breached = sum(1 for case in awaiting_cases if _sla_status(case, now) == "breached")
    sla_due_soon = sum(1 for case in awaiting_cases if _sla_status(case, now) == "due_soon")
    decided = await session.scalar(
        select(func.count()).select_from(Case).where(Case.decided_by.is_not(None))
    )
    overrides = await session.scalar(
        select(func.count()).select_from(Case).where(Case.override.is_(True))
    )
    cases = await session.scalars(select(Case).where(Case.created_at >= today))
    auto = sum(
        1
        for case in cases
        for traveller in case.travellers
        if traveller.get("decided_by") == "policy"
    )
    return Stats(
        awaiting_officer=len(awaiting_cases),
        auto_approved_today=auto,
        officer_decisions=decided or 0,
        overrides=overrides or 0,
        sla_breached=sla_breached,
        sla_due_soon=sla_due_soon,
    )


class RulesIn(BaseModel):
    values: dict[str, int]


@router.get("/rules")
async def read_rules(session: Session) -> dict[str, int]:
    return await thresholds(session)


@router.put("/rules")
async def update_rules(body: RulesIn, session: Session) -> dict[str, int]:
    unknown = set(body.values) - set(THRESHOLD_KEYS)
    if unknown:
        raise CGError("VALIDATION_ERROR", f"Unknown rule thresholds: {', '.join(sorted(unknown))}")
    for key, value in body.values.items():
        row = await session.get(RuleValue, key)
        if row is None:
            session.add(RuleValue(key=key, value={"v": value}))
        else:
            row.value = {"v": value}
    await session.commit()
    return await thresholds(session)
