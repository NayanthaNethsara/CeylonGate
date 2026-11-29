from typing import Any

from cg_portal.citizen_ai.tools.context import ToolContext


def build_railways_tools(ctx: ToolContext) -> list[Any]:
    """Create Sri Lanka Railways tools bound to the citizen's ToolContext."""

    async def search_trains(
        origin: str,
        destination: str,
        date: str,
        pax: int = 1,
        travel_class: str | None = None,
    ) -> dict[str, Any]:
        """Find trains (including intermediate stops) with seats free for citizens."""
        args: dict[str, Any] = {
            "origin": origin,
            "destination": destination,
            "date": date,
            "pax": max(1, pax),
        }
        if travel_class:
            args["class"] = travel_class
        return await ctx.call_mcp("railways.search_trains", args)

    async def get_train_schedule(train_no: str) -> dict[str, Any]:
        """Get a train's full route stops, LKR fares by class, and upcoming runs."""
        return await ctx.call_mcp("railways.get_train_schedule", {"train_no": train_no})

    async def get_train_booking(booking_id: str) -> dict[str, Any]:
        """Check live status, coach, seat numbers, platform, and delay for a train booking."""
        return await ctx.call_mcp("railways.get_booking", {"booking_id": booking_id})

    async def book_seats(
        run_id: str,
        people: int,
        summary: str,
        companion_names: list[str] | None = None,
    ) -> dict[str, Any]:
        """Prepare a train booking for the citizen to confirm. Pass companion_names or
        COMPANION_... aliases for saved family members. summary is one plain sentence in the
        citizen's language with train, date, time, class, people count, and LKR fare."""
        if not run_id.strip():
            return {"error": "VALIDATION_ERROR", "message": "A valid train run_id is required."}
        if people < 1:
            return {"error": "VALIDATION_ERROR", "message": "At least 1 seat is required."}
        travellers = ctx.vault.resolve_travellers(people, companion_names)
        return await ctx.propose(
            "railways.book_seats", {"run_id": run_id.strip(), "travellers": travellers}, summary
        )

    async def rebook_train(booking_id: str, new_run_id: str, summary: str) -> dict[str, Any]:
        """Prepare moving an existing train booking onto another run for confirmation."""
        if not booking_id.strip() or not new_run_id.strip():
            return {
                "error": "VALIDATION_ERROR",
                "message": "Both booking_id and new_run_id are required.",
            }
        return await ctx.propose(
            "railways.rebook_booking",
            {"booking_id": booking_id.strip(), "new_run_id": new_run_id.strip()},
            summary,
        )

    async def cancel_train_booking(booking_id: str, summary: str) -> dict[str, Any]:
        """Prepare cancelling an existing train booking for the citizen to confirm."""
        if not booking_id.strip():
            return {"error": "VALIDATION_ERROR", "message": "booking_id is required."}
        return await ctx.propose(
            "railways.cancel_booking", {"booking_id": booking_id.strip()}, summary
        )

    return [
        search_trains,
        get_train_schedule,
        get_train_booking,
        book_seats,
        rebook_train,
        cancel_train_booking,
    ]
