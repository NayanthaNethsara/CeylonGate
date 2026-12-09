"""What a field update is made of, shared by the officer assistant and the publishing service."""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from cg_common.parks import block_label
from pydantic import BaseModel, Field, model_validator

from cg_portal.access import Grant
from cg_portal.clients import gateway

SINHALA = re.compile(r"[඀-෿]")
TAMIL = re.compile(r"[஀-௿]")
STOPPING = ("close_block", "cancel_run", "delay_run")
# The changes each department publishes.
ACTIONS: dict[str, tuple[str, ...]] = {
    "wildlife": ("close_block", "open_block"),
    "railways": (
        "cancel_run",
        "restore_run",
        "delay_run",
        "add_carriage",
        "update_fare",
        "generate_runs",
    ),
}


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


class Effect(BaseModel):
    target: str
    total: int
    partner: int
    citizen: int


def target_name(target: str) -> str:
    return f"Train {target}" if target.isdigit() else block_label(target)


def check_changes(changes: list[ParsedChange], today: date) -> list[str]:
    """Plain checks the model is not trusted with."""
    warnings: list[str] = []
    for change in changes:
        if change.action == "no_change":
            continue
        name = target_name(change.target)
        if change.from_date and change.from_date < today:
            warnings.append(f"{name}: the start date {change.from_date} is in the past.")
        if change.from_date and change.to_date and change.to_date < change.from_date:
            warnings.append(f"{name}: the end date is before the start date.")
        if change.action in STOPPING and not (change.reason or "").strip():
            warnings.append(f"{name}: add a reason; the public and partners see it.")
    return warnings


async def compute_effects(changes: list[ParsedChange]) -> list[Effect]:
    """Bookings each closure or cancellation in the list would hit."""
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


@dataclass
class OfficerTurnInput:
    """One officer message and what the assistant needs to answer it."""

    grant: Grant
    text: str
    language: str
    today: date
    # The officer's live park or trains, as lines, and the targets they may change.
    field_state: str
    targets: set[str]
    # Earlier messages of the conversation as (officer, assistant) pairs, oldest first.
    history: list[tuple[str, str]]
    # The open draft the message may refine.
    draft: list[ParsedChange]
    conversation_id: str | None = None


@dataclass
class OfficerTurn:
    reply: str
    # The whole draft after this message, or None when the message left it alone
    # (a question, or a refusal).
    changes: list[ParsedChange] | None
    # The steps the assistant took, for the officer to see: {"tool", "status", "detail"}.
    steps: list[dict[str, str]] = field(default_factory=list)
