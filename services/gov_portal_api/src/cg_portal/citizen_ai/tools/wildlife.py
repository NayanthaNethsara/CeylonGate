from typing import Any

from cg_portal.citizen_ai.tools.context import ToolContext

MAX_WILDLIFE_PAX = 6
MAX_GROUP_JEEPS = 40


def build_wildlife_tools(ctx: ToolContext) -> list[Any]:
    """Create Wildlife Conservation and warden A2A tools bound to the citizen's ToolContext."""

    async def list_parks() -> dict[str, Any]:
        """List Sri Lankan national parks (Yala, Udawalawe, Wilpattu, Horton Plains) and fees."""
        return await ctx.call_mcp("wildlife.list_parks", {})

    async def get_park_status(park: str = "yala", date: str | None = None) -> dict[str, Any]:
        """Live park blocks: open or closed and why (yala, udawalawe, wilpattu, or horton)."""
        return await ctx.call_mcp("wildlife.get_park_status", {"park": park, "date": date})

    async def search_slots(
        date: str, park: str = "yala", block: str | None = None
    ) -> dict[str, Any]:
        """Find safari slots on a date for a park (yala, udawalawe, wilpattu, horton)."""
        return await ctx.call_mcp(
            "wildlife.search_slots", {"park": park, "date": date, "block": block}
        )

    async def get_permit(permit_no: str) -> dict[str, Any]:
        """Inspect a safari permit's park, block status, date, session, and fee in LKR."""
        return await ctx.call_mcp("wildlife.get_permit", {"permit_no": permit_no})

    async def book_permit(
        slot_id: str,
        people: int,
        summary: str,
        companion_names: list[str] | None = None,
    ) -> dict[str, Any]:
        """Prepare a safari permit (one jeep, 1-6 people) for the citizen to confirm. Pass
        companion_names or COMPANION_... aliases for saved family members."""
        if not slot_id.strip():
            return {"error": "VALIDATION_ERROR", "message": "A valid safari slot_id is required."}
        if people < 1 or people > MAX_WILDLIFE_PAX:
            return {
                "error": "VALIDATION_ERROR",
                "message": f"A safari jeep permit supports 1 to {MAX_WILDLIFE_PAX} people.",
            }
        travellers = ctx.vault.resolve_travellers(people, companion_names)
        return await ctx.propose(
            "wildlife.book_permit",
            {"slot_id": slot_id.strip(), "pax": people, "travellers": travellers},
            summary,
        )

    async def reschedule_permit(permit_no: str, new_slot_id: str, summary: str) -> dict[str, Any]:
        """Prepare moving an existing safari permit to another open slot for confirmation."""
        if not permit_no.strip() or not new_slot_id.strip():
            return {
                "error": "VALIDATION_ERROR",
                "message": "Both permit_no and new_slot_id are required.",
            }
        return await ctx.propose(
            "wildlife.reschedule_permit",
            {"permit_no": permit_no.strip(), "new_slot_id": new_slot_id.strip()},
            summary,
        )

    async def cancel_permit(permit_no: str, summary: str) -> dict[str, Any]:
        """Prepare cancelling an existing safari permit for the citizen to confirm."""
        if not permit_no.strip():
            return {"error": "VALIDATION_ERROR", "message": "permit_no is required."}
        return await ctx.propose(
            "wildlife.cancel_permit", {"permit_no": permit_no.strip()}, summary
        )

    async def request_closure_refund(
        permit_no: str, summary: str, reason: str = "Declined the alternative block"
    ) -> dict[str, Any]:
        """Prepare a wildlife refund request for a permit affected by a park block closure."""
        if not permit_no.strip():
            return {"error": "VALIDATION_ERROR", "message": "permit_no is required."}
        return await ctx.propose(
            "wildlife.refund",
            {"permit_no": permit_no.strip(), "reason": reason.strip() or "Block closure"},
            summary,
        )

    async def list_my_group_requests() -> dict[str, Any]:
        """List the citizen's group safari requests sent to the wildlife warden via A2A."""
        rows = await ctx.call_internal(
            "wildlife.group_permit_requests",
            "GET",
            "/internal/citizen/a2a/tasks",
            kind="a2a",
            params={"nic": ctx.nic},
        )
        if isinstance(rows, dict) and "error" in rows:
            return rows
        return {"requests": rows if isinstance(rows, list) else []}

    async def get_group_request_status(task_id: str) -> dict[str, Any]:
        """Check live warden decision or counter-offer for a group safari A2A task."""
        if not task_id.strip():
            return {"error": "VALIDATION_ERROR", "message": "task_id is required."}
        return await ctx.call_a2a(
            "a2a.get_task",
            {"jsonrpc": "2.0", "id": 1, "method": "GetTask", "params": {"id": task_id.strip()}},
        )

    async def request_group_safari(
        block_id: str,
        date: str,
        jeeps: int,
        summary: str,
        preferred_start: str = "06:00",
    ) -> dict[str, Any]:
        """Prepare a multi-jeep group safari request (reviewed asynchronously by the wildlife
        warden via A2A) for the citizen to confirm."""
        if not block_id.strip() or not date.strip():
            return {"error": "VALIDATION_ERROR", "message": "Both block_id and date are required."}
        if jeeps < 1 or jeeps > MAX_GROUP_JEEPS:
            return {
                "error": "VALIDATION_ERROR",
                "message": f"Group safari requests support 1 to {MAX_GROUP_JEEPS} jeeps.",
            }
        return await ctx.propose(
            "a2a.group_permit_request",
            {
                "block": block_id.strip(),
                "date": date.strip(),
                "jeeps": jeeps,
                "preferred_start": preferred_start.strip() or "06:00",
            },
            summary,
        )

    async def respond_to_group_safari(task_id: str, accept: bool, summary: str) -> dict[str, Any]:
        """Prepare accepting or declining a wildlife warden's counter-offer start time via A2A."""
        if not task_id.strip():
            return {"error": "VALIDATION_ERROR", "message": "task_id is required."}
        return await ctx.propose(
            "a2a.group_permit_reply", {"task_id": task_id.strip(), "accept": accept}, summary
        )

    return [
        list_parks,
        get_park_status,
        search_slots,
        get_permit,
        book_permit,
        reschedule_permit,
        cancel_permit,
        request_closure_refund,
        list_my_group_requests,
        get_group_request_status,
        request_group_safari,
        respond_to_group_safari,
    ]
