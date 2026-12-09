from datetime import date, timedelta
from typing import Any

from cg_common.errors import CGError

# The longest date range one lookup may cover.
MAX_RANGE_DAYS = 14


class ToolInputError(ValueError):
    pass


def parse_day(value: str, *, default: date | None = None) -> date:
    if not value.strip():
        if default is None:
            raise ToolInputError("A date is required, as YYYY-MM-DD.")
        return default
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ToolInputError(f"{value!r} is not a date; use YYYY-MM-DD.") from exc


def date_range(date_from: str, date_to: str, *, today: date) -> tuple[date, date]:
    start = parse_day(date_from, default=today)
    end = parse_day(date_to, default=start)
    if end < start:
        raise ToolInputError("The end date is before the start date.")
    if (end - start).days >= MAX_RANGE_DAYS:
        raise ToolInputError(f"Look up at most {MAX_RANGE_DAYS} days at a time.")
    return start, end


def days(start: date, end: date) -> list[date]:
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def tool_error(error: Exception) -> dict[str, Any]:
    """A tool failure the model can read and recover from. Never a stack trace."""
    if isinstance(error, CGError):
        return {"error": error.code, "message": error.message}
    return {"error": "INVALID_INPUT", "message": str(error)}
