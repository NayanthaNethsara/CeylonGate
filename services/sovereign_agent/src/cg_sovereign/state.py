from datetime import UTC, datetime

from cg_common.errors import CGError
from cg_common.telemetry import current_trace_id
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sovereign.models import Case, CaseEvent

TRANSITIONS: dict[str | None, set[str]] = {
    None: {"submitted"},
    "submitted": {"working", "rejected"},
    "working": {"input_required", "completed", "awaiting_officer", "rejected"},
    "input_required": {"working", "rejected"},
    "awaiting_officer": {"completed", "rejected", "input_required"},
    "completed": set(),
    "rejected": set(),
}


def can_move(current: str | None, target: str) -> bool:
    return target in TRANSITIONS.get(current, set())


def note(session: AsyncSession, case: Case, actor: str, text: str) -> None:
    """Add a timeline entry without changing the case's state."""
    session.add(
        CaseEvent(
            case_id=case.id,
            from_state=case.state,
            to_state=case.state,
            actor=actor,
            note=text,
            trace_id=current_trace_id(),
        )
    )


def move(session: AsyncSession, case: Case, target: str, actor: str, note: str) -> None:
    current = case.state or None
    if not can_move(current, target):
        raise CGError("CONFLICT", f"A case cannot move from {current} to {target}")
    session.add(
        CaseEvent(
            case_id=case.id,
            from_state=current,
            to_state=target,
            actor=actor,
            note=note,
            trace_id=current_trace_id(),
        )
    )
    case.state = target
    case.updated_at = datetime.now(UTC)
