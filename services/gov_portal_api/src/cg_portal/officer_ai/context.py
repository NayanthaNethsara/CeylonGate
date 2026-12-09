from dataclasses import dataclass, field
from datetime import date

from cg_common.parks import park_for_office

from cg_portal.access import Grant
from cg_portal.services.field_changes import OfficerTurnInput, ParsedChange


def draft_key(change: ParsedChange) -> str:
    """Changes that cannot both hold share a key: one state per block, one running state per
    train, one carriage or fare change per class."""
    if change.service == "wildlife":
        return change.target
    if change.action in ("cancel_run", "restore_run", "delay_run"):
        return f"{change.target}:run"
    if change.action in ("add_carriage", "update_fare"):
        return f"{change.target}:{change.action}:{change.travel_class or 'second'}"
    return f"{change.target}:{change.action}"


@dataclass
class OfficerContext:
    """What one officer turn works with. Tools read and edit it; the database is written only
    after the turn, by the field update service."""

    grant: Grant
    today: date
    language: str
    text: str
    field_state: str
    targets: set[str]
    history: list[tuple[str, str]]
    draft: dict[str, ParsedChange] = field(default_factory=dict)
    # Set when a tool edited the draft this turn.
    draft_touched: bool = False
    steps: list[dict[str, str]] = field(default_factory=list)
    tool_calls_count: int = 0
    # Set by the workflow as it runs.
    route: str = "chat"
    rounds: int = 0
    reply: str = ""
    refusal_category: str = "prompt_injection"

    @classmethod
    def from_turn(cls, turn: OfficerTurnInput) -> "OfficerContext":
        return cls(
            grant=turn.grant,
            today=turn.today,
            language=turn.language,
            text=turn.text,
            field_state=turn.field_state,
            targets=set(turn.targets),
            history=list(turn.history),
            draft={draft_key(change): change for change in turn.draft},
        )

    @property
    def department(self) -> str:
        return self.grant.staff.department_id

    @property
    def park(self) -> str | None:
        return park_for_office(self.grant.staff.office_id)

    def step(self, tool: str, detail: str = "", status: str = "ok") -> None:
        self.steps.append({"tool": tool, "status": status, "detail": detail})
