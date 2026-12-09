import json
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from cg_common.errors import CGError
from cg_common.ids import new_id
from cg_common.internal import Actor
from cg_common.parks import block_label, park_for_office
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.access import Grant
from cg_portal.clients import gateway
from cg_portal.demand import HORIZON_DAYS
from cg_portal.models import StateChange
from cg_portal.repositories import StateChangeRepository

PROMPT = (Path(__file__).parent.parent / "prompts" / "command_box.md").read_text()
NOT_UNDERSTOOD = "I could not understand this. Please rephrase."
SERVICES = ("wildlife", "railways")
# Earlier turns of a conversation sent back to the model, newest last.
CONTEXT_TURNS = 6
SINHALA = re.compile(r"[\u0D80-\u0DFF]")
TAMIL = re.compile(r"[\u0B80-\u0BFF]")
STOPPING = ("close_block", "cancel_run", "delay_run")


def detect_language(text: str) -> Literal["si", "ta", "en"]:
    """The officer's language, read from the script they typed in. Romanised text is "en"."""
    if SINHALA.search(text):
        return "si"
    if TAMIL.search(text):
        return "ta"
    return "en"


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
    target: str = Field(pattern=r"^([a-z]+-b\d+|\d{4})$")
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
    # A short answer to the officer in their language: what will happen, or one question.
    reply: str = ""


class InterpretIn(BaseModel):
    text: str = Field(min_length=3, max_length=1000)
    # Continue this conversation: the new message refines its open draft.
    conversation_id: str | None = None
    # Detected from the text when left out.
    language: Literal["si", "ta", "en"] | None = None


class Effect(BaseModel):
    target: str
    total: int
    partner: int
    citizen: int


class StateChangeOut(BaseModel):
    id: str
    conversation_id: str | None = None
    raw_text: str
    language: str
    status: str
    changes: list[ParsedChange]
    effects: list[Effect]
    source: str
    message: str | None
    # The assistant's answer to this message, in the officer's language.
    reply: str | None = None
    # Checks the officer should look at before publishing (past dates, missing reason, ...).
    warnings: list[str] = []
    officer_name: str | None = None
    created_at: datetime
    published_at: datetime | None


class ConversationSummary(BaseModel):
    id: str
    title: str
    status: str
    messages: int
    started_at: datetime
    updated_at: datetime


class ConfirmIn(BaseModel):
    changes: list[ParsedChange] | None = None


class ManualBlockStatusIn(BaseModel):
    status: Literal["open", "closed"]
    from_date: date | None = None
    to_date: date | None = None
    reason: str | None = None


class TrainStatusOut(BaseModel):
    train_no: str
    name: str
    origin: str
    destination: str
    depart_time: str
    status: Literal["running", "cancelled"]
    cancelled_dates: list[str]
    cancel_reason: str | None = None


async def compute_effects(changes: list[ParsedChange]) -> list[Effect]:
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


def check_changes(changes: list[ParsedChange], today: date) -> list[str]:
    """Plain checks the model is not trusted with."""
    warnings: list[str] = []
    for change in changes:
        if change.action == "no_change":
            continue
        name = _target_name(change.target)
        if change.from_date and change.from_date < today:
            warnings.append(f"{name}: the start date {change.from_date} is in the past.")
        if change.from_date and change.to_date and change.to_date < change.from_date:
            warnings.append(f"{name}: the end date is before the start date.")
        if change.action in STOPPING and not (change.reason or "").strip():
            warnings.append(f"{name}: add a reason; the public and partners see it.")
    return warnings


def _target_name(target: str) -> str:
    return f"Train {target}" if target.isdigit() else block_label(target)


async def serialize_state_change(
    record: StateChange, *, today: date | None = None, officer_name: str | None = None
) -> StateChangeOut:
    changes = [ParsedChange.model_validate(item) for item in record.parsed]
    draft = record.status == "draft"
    warnings = list(record.result.get("dropped", [])) if draft else []
    if draft and today is not None:
        warnings += check_changes(changes, today)
    return StateChangeOut(
        id=record.id,
        conversation_id=record.conversation_id,
        raw_text=record.raw_text,
        language=record.language,
        status=record.status,
        changes=changes,
        effects=await compute_effects(changes) if draft else [],
        source=record.result.get("source", "model"),
        message=None if changes else (record.result.get("reply") or NOT_UNDERSTOOD),
        reply=record.result.get("reply"),
        warnings=warnings,
        officer_name=officer_name,
        created_at=record.created_at,
        published_at=record.published_at,
    )


async def _load_draft(session: AsyncSession, change_id: str, grant: Grant) -> StateChange:
    record = await StateChangeRepository(session).get_by_id(change_id)
    if record is None or record.officer_id != grant.staff.id:
        raise CGError("NOT_FOUND", "Draft not found")
    if record.status != "draft":
        raise CGError("CONFLICT", f"This update is already {record.status}")
    return record


async def publish_change(change: ParsedChange, officer: Actor, *, today: date) -> dict[str, Any]:
    if change.action == "add_carriage":
        day = (change.from_date or today).isoformat()
        travel_class = change.travel_class or "second"
        return await gateway(
            "POST",
            "/internal/capacity",
            actor=officer,
            json={
                "run_id": f"{change.target}-{day}-{travel_class}",
                "seats": change.seats or 60,
            },
        )
    if change.action == "update_fare":
        travel_class = change.travel_class or "second"
        return await gateway(
            "PATCH",
            f"/internal/railways/trains/{change.target}",
            actor=officer,
            json={
                "fares_lkr": {travel_class: change.fare_lkr or 1500},
            },
        )
    if change.action == "generate_runs":
        start = change.from_date or today
        end = change.to_date or (start + timedelta(days=(change.days or 30) - 1))
        return await gateway(
            "POST",
            "/internal/railways/runs/generate",
            actor=officer,
            json={
                "train_no": change.target,
                "date_from": start.isoformat(),
                "date_to": end.isoformat(),
            },
        )
    return await gateway(
        "POST",
        "/internal/state-changes",
        actor=officer,
        json={
            "service": change.service,
            "action": change.action,
            "target": change.target,
            "from_date": change.from_date.isoformat() if change.from_date else None,
            "to_date": change.to_date.isoformat() if change.to_date else None,
            "delay_minutes": change.delay_minutes or 0,
            "reason": change.reason,
        },
    )


async def _field_state(grant: Grant, today: date) -> tuple[str, set[str]]:
    """What the officer can change right now, as lines for the model and the valid targets."""
    if grant.staff.department_id == "wildlife":
        park = park_for_office(grant.staff.office_id)
        if park is None:
            return "Park: none (this office runs no park).", set()
        blocks = await gateway("GET", f"/internal/wildlife/parks/{park}/status")
        lines = [f"Park: {park}. Blocks now:"]
        for block in blocks:
            state = block["status"]
            if block.get("closed_from") or block.get("closed_to"):
                state += f" {block.get('closed_from')} to {block.get('closed_to')}"
            if block.get("reason"):
                state += f" ({block['reason']})"
            lines.append(f"- {block['block_id']} {block['name']}: {state}")
        return "\n".join(lines), {str(block["block_id"]) for block in blocks}
    catalogue = await gateway("GET", "/internal/railways/trains")
    cancelled = {
        train.train_no: train.cancelled_dates for train in await build_train_statuses(today=today)
    }
    lines = ["Trains:"]
    for train in catalogue:
        number = str(train["train_no"])
        dates = cancelled.get(number) or []
        state = f"cancelled on {', '.join(dates[:5])}" if dates else "running"
        lines.append(
            f"- {number} {train['name']}, {train['origin']} to {train['destination']} "
            f"{str(train['depart_time'])[:5]}: {state}"
        )
    return "\n".join(lines), {str(train["train_no"]) for train in catalogue}


def _turn_line(record: StateChange) -> str:
    said = record.result.get("reply") or "; ".join(
        str(item.get("interpretation", "")) for item in record.parsed
    )
    return f"Officer: {record.raw_text}\nYou: {said or NOT_UNDERSTOOD} [{record.status}]"


async def interpret_command(
    session: AsyncSession,
    grant: Grant,
    body: InterpretIn,
    *,
    today: date,
    generate_fn: Callable[..., Awaitable[Any]],
) -> StateChangeOut:
    """Turn one officer message into a draft. In a conversation, the message refines the open
    draft, which is then replaced; nothing is published until the officer confirms."""
    if grant.staff.department_id not in SERVICES:
        raise CGError("FORBIDDEN", "Field updates are published by wildlife or railway staff")
    repo = StateChangeRepository(session)
    thread: list[StateChange] = []
    if body.conversation_id:
        thread = await repo.list_conversation(body.conversation_id, grant.staff.id)
        if not thread:
            raise CGError("NOT_FOUND", "Conversation not found")
    open_drafts = [item for item in thread if item.status == "draft"]
    language = body.language or detect_language(body.text)
    field_state, targets = await _field_state(grant, today)

    sections = [
        f"Today is {today.isoformat()} ({today:%A}).",
        f"Department: {grant.staff.department_id}",
        field_state,
    ]
    if thread:
        sections.append(
            "Earlier in this conversation:\n"
            + "\n".join(_turn_line(item) for item in thread[-CONTEXT_TURNS:])
        )
    if open_drafts:
        sections.append(
            "Open draft, not published yet (return the full updated list):\n"
            + json.dumps(open_drafts[-1].parsed, default=str)
        )
    sections.append(f"Language: {language}\nText: {body.text}")
    parsed = await generate_fn("OFFICER", PROMPT, "\n\n".join(sections), ParsedChanges)
    if parsed is None:
        raise CGError(
            "SERVICE_UNAVAILABLE",
            "The field update assistant is unavailable. Use the park or train dashboard to "
            "make the change by hand.",
        )

    changes: list[ParsedChange] = []
    dropped: list[str] = []
    for change in parsed.changes:
        if change.service != grant.staff.department_id:
            continue
        if change.target not in targets:
            dropped.append(f"Left out {change.target}: it is not one of yours to change.")
            continue
        changes.append(change)

    for item in open_drafts:
        item.status = "replaced"
    record = StateChange(
        id=new_id("chg"),
        officer_id=grant.staff.id,
        raw_text=body.text,
        language=language,
        parsed=[change.model_dump(mode="json") for change in changes],
        result={"source": "model", "reply": parsed.reply.strip() or None, "dropped": dropped},
    )
    record.conversation_id = body.conversation_id or record.id
    repo.add_record(record)
    await repo.commit()
    return await serialize_state_change(record, today=today)


async def list_conversations(session: AsyncSession, grant: Grant) -> list[ConversationSummary]:
    """The officer's own field-update conversations, latest first."""
    rows = await StateChangeRepository(session).list_recent_by_officer(grant.staff.id)
    grouped: dict[str, list[StateChange]] = {}
    for row in rows:
        grouped.setdefault(str(row.conversation_id), []).append(row)
    summaries = []
    for conversation_id, items in grouped.items():
        newest, oldest = items[0], items[-1]
        settled = next((item.status for item in items if item.status != "replaced"), "draft")
        summaries.append(
            ConversationSummary(
                id=conversation_id,
                title=oldest.raw_text[:120],
                status=settled,
                messages=len(items),
                started_at=oldest.created_at,
                updated_at=newest.created_at,
            )
        )
    return summaries[:30]


async def get_conversation(
    session: AsyncSession, conversation_id: str, grant: Grant, *, today: date
) -> list[StateChangeOut]:
    rows = await StateChangeRepository(session).list_conversation(conversation_id, grant.staff.id)
    if not rows:
        raise CGError("NOT_FOUND", "Conversation not found")
    return [await serialize_state_change(row, today=today) for row in rows]


async def confirm_draft(
    session: AsyncSession,
    change_id: str,
    body: ConfirmIn,
    grant: Grant,
    *,
    today: date,
) -> StateChangeOut:
    record = await _load_draft(session, change_id, grant)
    changes = body.changes or [ParsedChange.model_validate(item) for item in record.parsed]
    if not changes:
        raise CGError("VALIDATION_ERROR", NOT_UNDERSTOOD)
    if any(change.service != grant.staff.department_id for change in changes):
        raise CGError("FORBIDDEN", "You can only publish changes for your own department")
    for change in changes:
        if change.service == "wildlife":
            grant.require_block(change.target)
    published: list[dict[str, Any]] = []
    for change in changes:
        if change.action == "no_change":
            continue
        published.append(await publish_change(change, grant.actor, today=today))
    record.parsed = [change.model_dump(mode="json") for change in changes]
    record.status = "confirmed"
    record.published_at = datetime.now(UTC)
    record.result = {**record.result, "published": len(published)}
    await StateChangeRepository(session).commit()
    return await serialize_state_change(record)


async def cancel_draft(session: AsyncSession, change_id: str, grant: Grant) -> StateChangeOut:
    record = await _load_draft(session, change_id, grant)
    record.status = "cancelled"
    await StateChangeRepository(session).commit()
    return await serialize_state_change(record)


async def list_history(session: AsyncSession, grant: Grant) -> list[StateChangeOut]:
    """Published updates of the officer's department, with who published each."""
    repo = StateChangeRepository(session)
    rows = await repo.list_confirmed_by_department(grant.staff.department_id)
    names = await repo.officer_names({row.officer_id for row in rows})
    return [
        await serialize_state_change(row, officer_name=names.get(row.officer_id)) for row in rows
    ]


async def apply_manual_block_status(
    session: AsyncSession,
    block_id: str,
    body: ManualBlockStatusIn,
    grant: Grant,
    *,
    today: date,
) -> dict[str, Any]:
    grant.require_wildlife()
    grant.require_block(block_id)

    closing = body.status == "closed"
    from_date = (body.from_date or today) if closing else None
    to_date = (body.to_date or from_date) if closing and from_date else None
    if from_date and to_date and to_date < from_date:
        raise CGError("VALIDATION_ERROR", "End date must be on or after start date")
    reason = body.reason.strip() if body.reason else None

    result = await gateway(
        "POST",
        "/internal/state-changes",
        actor=grant.actor,
        json={
            "service": "wildlife",
            "action": "close_block" if closing else "open_block",
            "target": block_id,
            "from_date": from_date.isoformat() if from_date else None,
            "to_date": to_date.isoformat() if to_date else None,
            "delay_minutes": 0,
            "reason": reason if closing else None,
        },
    )
    block_name = block_label(block_id)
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


async def build_train_statuses(*, today: date) -> list[TrainStatusOut]:
    end = today + timedelta(days=HORIZON_DAYS - 1)
    runs = await gateway(
        "GET",
        "/internal/railways/runs",
        params={"date_from": today.isoformat(), "date_to": end.isoformat()},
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
