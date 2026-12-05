import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any, Literal

from cg_common.errors import CGError
from cg_common.ids import new_id
from cg_common.structured import generate_structured
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select

from cg_portal.access import Grant, requires
from cg_portal.catalogue import park_office
from cg_portal.clients import gateway
from cg_portal.db import Session
from cg_portal.demand import HORIZON_DAYS
from cg_portal.models import Staff, StateChange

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


NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
DAYS = r"(\d+|" + "|".join(NUMBER_WORDS) + r")\s+days?"


def _days(clause: str) -> int:
    match = re.search(DAYS, clause)
    if not match:
        return 1
    raw = match.group(1)
    return int(raw) if raw.isdigit() else NUMBER_WORDS[raw]


def _reason(clause: str) -> str | None:
    match = re.search(r"(?:due to|because of)\s+([a-z ]+)", clause)
    return match.group(1).strip().capitalize() if match else None


TRAIN_NAMES = {
    "podi menike": "1005",
    "udarata menike": "1015",
    "ella odyssey": "1045",
    "denuwara menike": "1047",
    "intercity express": "1001",
}


def _train_target(clause: str) -> str | None:
    if train := re.search(r"\btrain\s*(?:no\.?\s*)?(\d{4})\b", clause):
        return train.group(1)
    for name, number in TRAIN_NAMES.items():
        if name in clause:
            return number
    return None


def _travel_class(clause: str) -> Literal["first", "second", "observation"]:
    if "first" in clause or "1st" in clause:
        return "first"
    if "observation" in clause or "obs" in clause:
        return "observation"
    return "second"


def _train_change(clause: str, today: date) -> ParsedChange | None:
    target = _train_target(clause)
    if not target:
        return None
    reason = _reason(clause)
    if re.search(r"\b(cancel|cancelled|suspend|suspended)\b", clause):
        end = today + timedelta(days=_days(clause) - 1)
        return ParsedChange(
            service="railways",
            action="cancel_run",
            target=target,
            from_date=today,
            to_date=end,
            reason=reason,
            interpretation=(
                f"Train {target} will not run from {today:%a %d %b} to {end:%a %d %b}"
                + (f" because of {reason.lower()}." if reason else ".")
            ),
        )
    if re.search(r"\b(delay|delayed|late)\b", clause):
        mins_match = re.search(r"(\d+)\s*(?:min|minutes?|mins?)", clause)
        minutes = int(mins_match.group(1)) if mins_match else 30
        end = today + timedelta(days=_days(clause) - 1)
        return ParsedChange(
            service="railways",
            action="delay_run",
            target=target,
            from_date=today,
            to_date=end,
            delay_minutes=minutes,
            reason=reason,
            interpretation=(
                f"Train {target} will be delayed by {minutes} minutes from {today:%a %d %b} "
                f"to {end:%a %d %b}" + (f" due to {reason.lower()}." if reason else ".")
            ),
        )
    if re.search(r"\bcarriage\b|\badd\b.*\bseats?\b", clause):
        seats_match = re.search(r"(\d+)\s*(?:seat|seats?)", clause)
        seats = int(seats_match.group(1)) if seats_match else 60
        travel_class = _travel_class(clause)
        return ParsedChange(
            service="railways",
            action="add_carriage",
            target=target,
            from_date=today,
            seats=seats,
            travel_class=travel_class,
            interpretation=(
                f"Add a {seats}-seat {travel_class} class carriage to train {target} on "
                f"{today:%a %d %b}."
            ),
        )
    if re.search(r"\b(fare|price)\b", clause):
        amount_match = re.search(r"\bto\s+(?:lkr\s*)?(\d{3,5})\b|(?:lkr\s*)(\d{3,5})\b", clause)
        fare = int(amount_match.group(1) or amount_match.group(2)) if amount_match else None
        if fare:
            travel_class = _travel_class(clause)
            return ParsedChange(
                service="railways",
                action="update_fare",
                target=target,
                travel_class=travel_class,
                fare_lkr=fare,
                interpretation=(f"Set {travel_class} class fare on train {target} to LKR {fare}."),
            )
    if re.search(r"\b(generate|schedule|seed)\b", clause):
        days = _days(clause) if re.search(DAYS, clause) else 30
        end = today + timedelta(days=days - 1)
        return ParsedChange(
            service="railways",
            action="generate_runs",
            target=target,
            from_date=today,
            to_date=end,
            days=days,
            interpretation=(
                f"Generate scheduled runs for train {target} "
                f"from {today:%a %d %b} to {end:%a %d %b}."
            ),
        )
    if re.search(r"\b(restore|resume|resumes|running again|runs again)\b", clause):
        end = today + timedelta(days=_days(clause) - 1)
        return ParsedChange(
            service="railways",
            action="restore_run",
            target=target,
            from_date=today,
            to_date=end,
            interpretation=f"Train {target} will run again from {today:%a %d %b}.",
        )
    return None


def rule_parse(text: str, today: date) -> list[ParsedChange]:
    changes: list[ParsedChange] = []
    for clause in re.split(r"[;.]| and ", text.lower()):
        if train_change := _train_change(clause, today):
            changes.append(train_change)
            continue
        block = re.search(r"block\s*(\d)", clause)
        if not block or not 1 <= int(block.group(1)) <= 5:
            continue
        target = f"yala-b{block.group(1)}"
        name = f"Block {block.group(1)}"
        reason = _reason(clause)
        if re.search(r"\b(close|closed|shut)\b", clause):
            end = today + timedelta(days=_days(clause) - 1)
            changes.append(
                ParsedChange(
                    service="wildlife",
                    action="close_block",
                    target=target,
                    from_date=today,
                    to_date=end,
                    reason=reason,
                    interpretation=(
                        f"{name} will be closed from {today:%a %d %b} to {end:%a %d %b}"
                        + (f" because of {reason.lower()}." if reason else ".")
                    ),
                )
            )
        elif re.search(r"\b(keep|stays?|remain)\b.*\bopen\b", clause):
            changes.append(
                ParsedChange(
                    service="wildlife",
                    action="no_change",
                    target=target,
                    interpretation=f"{name} stays open. Nothing will be published for it.",
                )
            )
        elif re.search(r"\b(open|reopen)\b", clause):
            changes.append(
                ParsedChange(
                    service="wildlife",
                    action="open_block",
                    target=target,
                    interpretation=f"{name} will be opened again.",
                )
            )
    return changes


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
    source = "model"
    changes = parsed.changes if parsed else []
    if parsed is None:
        source = "rules"
        changes = rule_parse(body.text, today)
    changes = [change for change in changes if change.service == grant.staff.department_id]
    record = StateChange(
        id=new_id("chg"),
        officer_id=grant.staff.id,
        raw_text=body.text,
        language=body.language,
        parsed=[change.model_dump(mode="json") for change in changes],
        result={"source": source},
    )
    session.add(record)
    await session.commit()
    return await _out(record)


class ConfirmIn(BaseModel):
    changes: list[ParsedChange] | None = None


async def _draft(session: Session, change_id: str, grant: Grant) -> StateChange:
    record = await session.get(StateChange, change_id)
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
    rows = await session.scalars(
        select(StateChange)
        .join(Staff, Staff.id == StateChange.officer_id)
        .where(
            StateChange.status == "confirmed",
            Staff.department_id == grant.staff.department_id,
        )
        .order_by(StateChange.published_at.desc())
        .limit(20)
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
    session.add(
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
    await session.commit()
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
