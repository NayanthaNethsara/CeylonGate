"""Tools that edit the officer's draft. A draft is never live: only the officer's Confirm
button publishes it, so no tool here can change a park or a train."""

from typing import Any

from pydantic import ValidationError

from cg_portal.officer_ai.context import OfficerContext, draft_key
from cg_portal.officer_ai.tools.common import ToolInputError, parse_day, tool_error
from cg_portal.services.field_changes import (
    ACTIONS,
    ParsedChange,
    check_changes,
    compute_effects,
    target_name,
)


def describe(change: ParsedChange) -> dict[str, Any]:
    return {
        key: value
        for key, value in change.model_dump(mode="json").items()
        if value not in (None, "") and key != "service"
    }


async def draft_view(ctx: OfficerContext) -> dict[str, Any]:
    """The draft as the officer will see it: changes, checks and the bookings each one hits."""
    changes = list(ctx.draft.values())
    return {
        "draft": [describe(change) for change in changes],
        "warnings": check_changes(changes, ctx.today),
        "affected_bookings": [effect.model_dump() for effect in await compute_effects(changes)],
        "published": False,
    }


def build_draft_tools(ctx: OfficerContext) -> list[Any]:
    allowed = ACTIONS.get(ctx.department, ())

    async def set_change(
        action: str,
        target: str,
        summary: str,
        from_date: str = "",
        to_date: str = "",
        reason: str = "",
        delay_minutes: int = 0,
        seats: int = 0,
        travel_class: str = "",
        fare_lkr: int = 0,
        days: int = 0,
    ) -> dict[str, Any]:
        """Add one change to the draft, or replace the draft's change for the same block or
        train. Nothing is published: the officer confirms the draft.

        action: one of the actions your department may draft.
        target: a block ID such as yala-b2, or a train number such as 1005.
        summary: one plain sentence saying what changes, in English.
        from_date, to_date: YYYY-MM-DD. A one-day change has the same date in both.
        reason: shown to the public and partners; needed to close, cancel or delay.
        """
        try:
            if action not in allowed:
                raise ToolInputError(f"Your department may draft only: {', '.join(allowed)}.")
            clean_target = target.strip().lower()
            if clean_target not in ctx.targets:
                raise ToolInputError(f"{target} is not one of yours to change.")
            start = parse_day(from_date) if from_date.strip() else None
            change = ParsedChange(
                service=ctx.department,  # type: ignore[arg-type]
                action=action,  # type: ignore[arg-type]
                target=clean_target,
                from_date=start,
                to_date=parse_day(to_date) if to_date.strip() else start,
                reason=reason.strip() or None,
                delay_minutes=delay_minutes or None,
                seats=seats or None,
                travel_class=travel_class or None,  # type: ignore[arg-type]
                fare_lkr=fare_lkr or None,
                days=days or None,
                interpretation=summary.strip() or f"{action} {clean_target}",
            )
        except (ToolInputError, ValidationError) as error:
            ctx.step("draft.set_change", target, status="error")
            return tool_error(ToolInputError(str(error).splitlines()[0]))
        ctx.draft[draft_key(change)] = change
        ctx.draft_touched = True
        ctx.step("draft.set_change", target_name(clean_target))
        return await draft_view(ctx)

    async def remove_change(target: str, action: str = "") -> dict[str, Any]:
        """Take a block's or train's change out of the draft. Give the action as well when the
        train has more than one change."""
        clean_target = target.strip().lower()
        keys = [
            key
            for key, change in ctx.draft.items()
            if change.target == clean_target and (not action or change.action == action)
        ]
        if not keys:
            ctx.step("draft.remove_change", target, status="error")
            return tool_error(ToolInputError(f"The draft has no change for {target}."))
        for key in keys:
            del ctx.draft[key]
        ctx.draft_touched = True
        ctx.step("draft.remove_change", target_name(clean_target))
        return await draft_view(ctx)

    async def discard_draft() -> dict[str, Any]:
        """Drop the whole draft when the officer asks to start over or forget it."""
        ctx.draft.clear()
        ctx.draft_touched = True
        ctx.step("draft.discard")
        return {"draft": [], "published": False}

    return [set_change, remove_change, discard_draft]
