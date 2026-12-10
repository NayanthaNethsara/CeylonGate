import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from cg_portal.citizen_ai.tools import ToolContext

MAX_HISTORY_CHARS = 500


@dataclass
class CitizenTurnState:
    """Everything one citizen turn knows, shared by the graph's nodes. It is rebuilt from the
    database every turn, so any portal instance can take the next message."""

    tools: ToolContext
    text: str
    today: date
    # (role, content) of the stored messages before this one, oldest first: `user`,
    # `assistant`, or `system` for a government update written into the chat.
    history: list[tuple[str, str]] = field(default_factory=list)
    summary: str = ""
    memory: str = ""
    requests: str = ""
    route: str = ""
    reply: str = ""
    rounds: int = 0

    @property
    def language(self) -> str:
        return self.tools.language

    def step(self, name: str, *, status: str = "ok") -> None:
        self.tools.trace.append({"name": name, "kind": "workflow", "status": status})


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else f"{text[: limit - 1]}…"


SPEAKERS = {"user": "Citizen", "assistant": "Assistant", "system": "Government update"}


def history_lines(state: CitizenTurnState) -> str:
    lines = [f"Summary of older messages:\n{state.summary}"] if state.summary.strip() else []
    lines += [
        f"{SPEAKERS.get(role, 'Assistant')}: {_clip(content, MAX_HISTORY_CHARS)}"
        for role, content in state.history
    ]
    return "\n".join(lines) or "(this is the first message)"


def recent_exchange(state: CitizenTurnState) -> str:
    """The last thing the citizen and the assistant said, for the router's short prompt."""
    said = [(role, content) for role, content in state.history if role != "system"][-2:]
    return " / ".join(f"{SPEAKERS[role]}: {_clip(content, 300)}" for role, content in said) or (
        "(none)"
    )


CALENDAR_DAYS = 14


def today_line(state: CitizenTurnState) -> str:
    return f"{state.today.isoformat()} ({state.today:%A})"


def calendar_lines(state: CitizenTurnState) -> str:
    """The next two weeks with their weekdays, so "next Saturday" and the day names in a reply
    come from a table, not from the model's arithmetic."""
    return ", ".join(
        f"{day:%a %d %b} = {day.isoformat()}"
        for day in (state.today + timedelta(days=offset) for offset in range(CALENDAR_DAYS))
    )


MAX_RESULT_CHARS = 2500
MAX_RESULTS_CHARS = 9000
# Long lists the reply never needs to be checked against.
BULKY_KEYS = frozenset({"stops", "highlights", "travellers"})


def _compact(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _compact(item) for key, item in value.items() if key not in BULKY_KEYS}
    if isinstance(value, list):
        return [_compact(item) for item in value]
    return value


def result_lines(state: CitizenTurnState) -> str:
    """What the services returned this turn, newest last, cut to fit the verifier's prompt."""
    lines = [
        f"{name}: " + json.dumps(_compact(result), default=str, ensure_ascii=False)
        for name, result in state.tools.results
    ]
    lines = [line[:MAX_RESULT_CHARS] for line in lines]
    text = "\n".join(lines)
    return text[-MAX_RESULTS_CHARS:] if text else "(no look-ups this turn)"
