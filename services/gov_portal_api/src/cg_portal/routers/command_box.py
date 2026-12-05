import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any, Literal

from cg_common.errors import CGError
from cg_common.ids import new_id
from cg_common.structured import generate_structured
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, model_validator

from cg_portal.access import Grant, requires
from cg_portal.catalogue import park_office
from cg_portal.clients import gateway
from cg_portal.db import Session
from cg_portal.demand import HORIZON_DAYS
from cg_portal.models import StateChange
from cg_portal.repositories import StateChangeRepository

router = APIRouter(prefix="/command-box", tags=["command box"])
PROMPT = (Path(__file__).parent.parent / "prompts" / "command_box.md").read_text()
Publish = Annotated[Grant, Depends(requires("publish_field_update"))]
NOT_UNDERSTOOD = "I could not understand this. Please rephrase."
SERVICES = ("wildlife", "railways")


class ParsedChange(BaseModel):
    service: Literal["wildlife", "railways"]
    action: Literal[
        "close_block",
        "open_block",
        "cancel_run",
        "restore_run",
        "delay_run",
        "add_carriage",
        "update_fare",
        "generate_runs",
        "no_change",
    ]
    target: str = Field(pattern=r"^(yala-b[1-5]|\d{4})$")
    from_date: date | None = None
    to_date: date | None = None
    delay_minutes: int | None = None
    seats: int | None = None
    travel_class: Literal["first", "second", "observation"] | None = None
    fare_lkr: int | None = None
    days: int | None = None
    reason: str | None = None
    interpretation: str

    @model_validator(mode="after")
    def target_fits_service(self) -> "ParsedChange":
        if (self.service == "railways") != self.target.isdigit():
            raise ValueError("Railway changes name a train number; park changes name a block")
        return self


class ParsedChanges(BaseModel):
    changes: list[ParsedChange]


class InterpretIn(BaseModel):
    text: str = Field(min_length=3, max_length=1000)
    language: Literal["si", "ta", "en"] = "en"


class Effect(BaseModel):
    target: str
    total: int
    partner: int
    citizen: int


class StateChangeOut(BaseModel):
    id: str
    raw_text: str
    language: str
    status: str
    changes: list[ParsedChange]
    effects: list[Effect]
    source: str
    message: str | None
    created_at: datetime
    published_at: datetime | None


async def _effects(changes: list[ParsedChange]) -> list[Effect]:
    effects = []
    for change in changes:
        if change.action in ("close_block", "cancel_run") and change.from_date:
            affected = await gateway(
                "GET",
                "/internal/state-changes/effect",
                params={
                    "service": change.service,
                    "target": change.target,
                    "date_from": change.from_date.isoformat(),
                    "date_to": (change.to_date or change.from_date).isoformat(),
                },
            )
            effects.append(
                Effect(
                    target=change.target,
                    total=affected["total"],
                    partner=affected["partner"],
                    citizen=affected["citizen"],
                )
            )
    return effects


async def _out(record: StateChange) -> StateChangeOut:
    changes = [ParsedChange.model_validate(item) for item in record.parsed]
    return StateChangeOut(
        id=record.id,
        raw_text=record.raw_text,
        language=record.language,
        status=record.status,
        changes=changes,
        effects=await _effects(changes) if record.status == "draft" else [],
        source=record.result.get("source", "model"),
        message=None if changes else NOT_UNDERSTOOD,
        created_at=record.created_at,
        published_at=record.published_at,
    )


def _today() -> date:
    return date.today()


@router.post("/interpret", response_model=StateChangeOut)
async def interpret(body: InterpretIn, grant: Publish, session: Session) -> StateChangeOut:
    if grant.staff.department_id not in SERVICES:
        raise CGError("FORBIDDEN", "Field updates are published by wildlife or railway staff")
    today = _today()
    parsed = await generate_structured(
        "OFFICER",
        PROMPT,
        f"Today is {today.isoformat()} ({today:%A}).\nLanguage: {body.language}\nText: {body.text}",
        ParsedChanges,
    )
    if parsed is None:
        raise CGError(
            "SERVICE_UNAVAILABLE",
            "AI command interpreter is unavailable. Use the manual dashboard or check model "
            "configuration.",
        )
    changes = [change for change in parsed.changes if change.service == grant.staff.department_id]
    repo = StateChangeRepository(session)
    record = StateChange(
        id=new_id("chg"),
        officer_id=grant.staff.id,
        raw_text=body.text,
        language=body.language,
        parsed=[change.model_dump(mode="json") for change in changes],
        result={"source": "model"},
    )
    repo.add_record(record)
    await repo.commit()
    return await _out(record)


class ConfirmIn(BaseModel):
    changes: list[ParsedChange] | None = None


async def _draft(session: Session, change_id: str, grant: Grant) -> StateChange:
    record = await StateChangeRepository(session).get_by_id(change_id)
    if record is None or record.officer_id != grant.staff.id:
        raise CGError("NOT_FOUND", "Draft not found")
    if record.status != "draft":
        raise CGError("CONFLICT", f"This update is already {record.status}")
    return record


async def _publish_change(change: ParsedChange, officer_id: str) -> dict[str, Any]:
    if change.action == "add_carriage":
        day = (change.from_date or _today()).isoformat()
        travel_class = change.travel_class or "second"
        return await gateway(
            "POST",
            "/internal/capacity",
            json={
                "run_id": f"{change.target}-{day}-{travel_class}",
                "seats": change.seats or 60,
                "decided_by": officer_id,
            },
        )
    if change.action == "update_fare":
        travel_class = change.travel_class or "second"
        return await gateway(
            "PATCH",
            f"/internal/railways/trains/{change.target}",
            json={
                "fares_lkr": {travel_class: change.fare_lkr or 1500},
                "decided_by": officer_id,
            },
        )
    if change.action == "generate_runs":
        start = change.from_date or _today()
        end = change.to_date or (start + timedelta(days=(change.days or 30) - 1))
        return await gateway(
            "POST",
            "/internal/railways/runs/generate",
            json={
                "train_no": change.target,
                "date_from": start.isoformat(),
                "date_to": end.isoformat(),
                "decided_by": officer_id,
            },
        )
    return await gateway(
        "POST",
        "/internal/state-changes",
        json={
            "service": change.service,
            "action": change.action,
            "target": change.target,
            "from_date": change.from_date.isoformat() if change.from_date else None,
            "to_date": change.to_date.isoformat() if change.to_date else None,
            "delay_minutes": change.delay_minutes or 0,
            "reason": change.reason,
            "officer_id": officer_id,
        },
    )


@router.post("/{change_id}/confirm", response_model=StateChangeOut)
async def confirm(
    change_id: str, body: ConfirmIn, grant: Publish, session: Session
) -> StateChangeOut:
    record = await _draft(session, change_id, grant)
    changes = body.changes or [ParsedChange.model_validate(item) for item in record.parsed]
    if not changes:
        raise CGError("VALIDATION_ERROR", NOT_UNDERSTOOD)
    if any(change.service != grant.staff.department_id for change in changes):
        raise CGError("FORBIDDEN", "You can only publish changes for your own department")
    for change in changes:
        if change.service == "wildlife":
            grant.require_office(park_office(change.target))
    published: list[dict[str, Any]] = []
    for change in changes:
        if change.action == "no_change":
            continue
        published.append(await _publish_change(change, grant.staff.id))
    record.parsed = [change.model_dump(mode="json") for change in changes]
    record.status = "confirmed"
    record.published_at = datetime.now(UTC)
    record.result = {**record.result, "published": len(published)}
    await session.commit()
    return await _out(record)


@router.post("/{change_id}/cancel", response_model=StateChangeOut)
async def cancel(change_id: str, grant: Publish, session: Session) -> StateChangeOut:
    record = await _draft(session, change_id, grant)
    record.status = "cancelled"
    await session.commit()
    return await _out(record)


@router.get("/history", response_model=list[StateChangeOut])
async def history(grant: Publish, session: Session) -> list[StateChangeOut]:
    rows = await StateChangeRepository(session).list_confirmed_by_department(
        grant.staff.department_id
    )
    return [await _out(row) for row in rows]


@router.get("/park-status")
async def park_status(_grant: Publish) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/wildlife/parks/yala/status")


@router.get("/park-slots")
async def park_slots(
    grant: Publish,
    day: Annotated[date | None, Query(alias="date")] = None,
    block: str | None = None,
) -> list[dict[str, Any]]:
    if grant.staff.department_id != "wildlife":
        raise CGError("FORBIDDEN", "Park slots are available to wildlife staff only")
    params = {"park": "yala", "date": (day or _today()).isoformat()}
    if block:
        params["block"] = block
    return await gateway("GET", "/internal/wildlife/slots", params=params)


class ManualBlockStatusIn(BaseModel):
    status: Literal["open", "closed"]
    from_date: date | None = None
    to_date: date | None = None
    reason: str | None = None


@router.post("/blocks/{block_id}/status")
async def set_block_status(
    block_id: str,
    body: ManualBlockStatusIn,
    grant: Publish,
    session: Session,
) -> dict[str, Any]:
    if grant.staff.department_id != "wildlife":
        raise CGError("FORBIDDEN", "Park blocks are updated by wildlife staff only")
    if not re.fullmatch(r"yala-b[1-5]", block_id):
        raise CGError("VALIDATION_ERROR", "Unknown Yala block")
    grant.require_office(park_office(block_id))

    closing = body.status == "closed"
    from_date = (body.from_date or _today()) if closing else None
    to_date = (body.to_date or from_date) if closing and from_date else None
    if from_date and to_date and to_date < from_date:
        raise CGError("VALIDATION_ERROR", "End date must be on or after start date")
    reason = body.reason.strip() if body.reason else None

    result = await gateway(
        "POST",
        "/internal/state-changes",
        json={
            "service": "wildlife",
            "action": "close_block" if closing else "open_block",
            "target": block_id,
            "from_date": from_date.isoformat() if from_date else None,
            "to_date": to_date.isoformat() if to_date else None,
            "delay_minutes": 0,
            "reason": reason if closing else None,
            "officer_id": grant.staff.id,
        },
    )
    block_name = f"Block {block_id.replace('yala-b', '')}"
    summary_text = (
        f"Manual update: close {block_name} from {from_date.isoformat()} to "
        f"{to_date.isoformat()}" + (f" ({reason})" if reason else "")
        if closing and from_date and to_date
        else f"Manual update: reopen {block_name}"
    )
    change = ParsedChange(
        service="wildlife",
        action="close_block" if closing else "open_block",
        target=block_id,
        from_date=from_date,
        to_date=to_date,
        reason=reason if closing else None,
        interpretation=summary_text,
    )
    repo = StateChangeRepository(session)
    repo.add_record(
        StateChange(
            id=new_id("chg"),
            officer_id=grant.staff.id,
            raw_text=summary_text,
            language="en",
            parsed=[change.model_dump(mode="json")],
            status="confirmed",
            published_at=datetime.now(UTC),
            result={"source": "manual", "published": 1},
        )
    )
    await repo.commit()
    return result


class TrainStatusOut(BaseModel):
    train_no: str
    name: str
    origin: str
    destination: str
    depart_time: str
    status: Literal["running", "cancelled"]
    cancelled_dates: list[str]
    cancel_reason: str | None = None


@router.get("/train-status", response_model=list[TrainStatusOut])
async def train_status(_grant: Publish) -> list[TrainStatusOut]:
    start = _today()
    end = start + timedelta(days=HORIZON_DAYS - 1)
    runs = await gateway(
        "GET",
        "/internal/railways/runs",
        params={"date_from": start.isoformat(), "date_to": end.isoformat()},
    )
    grouped: dict[str, TrainStatusOut] = {}
    for run in runs:
        number = str(run["train_no"])
        entry = grouped.get(number)
        if entry is None:
            entry = TrainStatusOut(
                train_no=number,
                name=str(run["name"]),
                origin=str(run["origin"]),
                destination=str(run["destination"]),
                depart_time=str(run["depart_time"])[:5],
                status="running",
                cancelled_dates=[],
            )
            grouped[number] = entry
        if run.get("status") == "cancelled":
            entry.status = "cancelled"
            day = str(run["date"])
            if day not in entry.cancelled_dates:
                entry.cancelled_dates.append(day)
            if not entry.cancel_reason and run.get("cancel_reason"):
                entry.cancel_reason = str(run["cancel_reason"])
    for entry in grouped.values():
        entry.cancelled_dates.sort()
    return sorted(grouped.values(), key=lambda item: (item.origin, item.depart_time, item.train_no))
