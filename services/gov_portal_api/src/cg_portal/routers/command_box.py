import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any, Literal

from cg_common.errors import CGError
from cg_common.ids import new_id
from cg_common.structured import generate_structured
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from cg_portal.access import Grant, requires
from cg_portal.clients import gateway
from cg_portal.db import Session
from cg_portal.models import StateChange

router = APIRouter(prefix="/command-box", tags=["command box"])
PROMPT = (Path(__file__).parent.parent / "prompts" / "command_box.md").read_text()
Publish = Annotated[Grant, Depends(requires("publish_field_update"))]
NOT_UNDERSTOOD = "I could not understand this. Please rephrase."


class ParsedChange(BaseModel):
    service: Literal["wildlife"]
    action: Literal["close_block", "open_block", "no_change"]
    target: str = Field(pattern=r"^yala-b[1-5]$")
    from_date: date | None = None
    to_date: date | None = None
    reason: str | None = None
    interpretation: str


class ParsedChanges(BaseModel):
    changes: list[ParsedChange]


NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}


def rule_parse(text: str, today: date) -> list[ParsedChange]:
    changes: list[ParsedChange] = []
    for clause in re.split(r"[;.]| and ", text.lower()):
        block = re.search(r"block\s*(\d)", clause)
        if not block or not 1 <= int(block.group(1)) <= 5:
            continue
        target = f"yala-b{block.group(1)}"
        name = f"Block {block.group(1)}"
        reason_match = re.search(r"(?:due to|because of)\s+([a-z ]+)", clause)
        reason = reason_match.group(1).strip().capitalize() if reason_match else None
        if re.search(r"\b(close|closed|shut)\b", clause):
            days_match = re.search(r"(\d+|" + "|".join(NUMBER_WORDS) + r")\s+days?", clause)
            days = 1
            if days_match:
                raw = days_match.group(1)
                days = int(raw) if raw.isdigit() else NUMBER_WORDS[raw]
            end = today + timedelta(days=days - 1)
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
        if change.action == "close_block" and change.from_date and change.to_date:
            affected = await gateway(
                "GET",
                "/internal/state-changes/effect",
                params={
                    "block": change.target,
                    "date_from": change.from_date.isoformat(),
                    "date_to": change.to_date.isoformat(),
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


@router.post("/interpret", response_model=StateChangeOut)
async def interpret(body: InterpretIn, grant: Publish, session: Session) -> StateChangeOut:
    if grant.staff.department_id != "wildlife":
        raise CGError("FORBIDDEN", "Park updates are published by wildlife staff")
    today = date.today()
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


@router.post("/{change_id}/confirm", response_model=StateChangeOut)
async def confirm(
    change_id: str, body: ConfirmIn, grant: Publish, session: Session
) -> StateChangeOut:
    record = await _draft(session, change_id, grant)
    changes = body.changes or [ParsedChange.model_validate(item) for item in record.parsed]
    if not changes:
        raise CGError("VALIDATION_ERROR", NOT_UNDERSTOOD)
    published: list[dict[str, Any]] = []
    for change in changes:
        if change.action == "no_change":
            continue
        published.append(
            await gateway(
                "POST",
                "/internal/state-changes",
                json={
                    "service": change.service,
                    "action": change.action,
                    "target": change.target,
                    "from_date": change.from_date.isoformat() if change.from_date else None,
                    "to_date": change.to_date.isoformat() if change.to_date else None,
                    "reason": change.reason,
                    "officer_id": grant.staff.id,
                },
            )
        )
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
async def history(_grant: Publish, session: Session) -> list[StateChangeOut]:
    rows = await session.scalars(
        select(StateChange)
        .where(StateChange.status == "confirmed")
        .order_by(StateChange.published_at.desc())
        .limit(20)
    )
    return [await _out(row) for row in rows]


@router.get("/park-status")
async def park_status(_grant: Publish) -> list[dict[str, Any]]:
    return await gateway("GET", "/internal/wildlife/parks/yala/status")
