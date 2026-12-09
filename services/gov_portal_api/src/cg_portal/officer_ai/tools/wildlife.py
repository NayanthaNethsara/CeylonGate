"""Read-only lookups for a warden, always scoped to the park their office runs. They return
counts, never who booked."""

from typing import Any

from cg_common.parks import block_label, in_park

from cg_portal.clients import gateway
from cg_portal.officer_ai.context import OfficerContext
from cg_portal.officer_ai.tools.common import ToolInputError, date_range, days, tool_error


def build_wildlife_tools(ctx: OfficerContext) -> list[Any]:
    def own_park() -> str:
        if ctx.park is None:
            raise ToolInputError("Your office does not run a national park.")
        return ctx.park

    def own_block(block_id: str) -> str:
        block = block_id.strip().lower()
        if block not in ctx.targets:
            raise ToolInputError(f"{block_id} is not a block in your park.")
        return block

    async def park_status() -> dict[str, Any]:
        """Current state of every block in your park: open or closed, closure dates, reason."""
        try:
            blocks = await gateway("GET", f"/internal/wildlife/parks/{own_park()}/status")
        except Exception as error:
            ctx.step("wildlife.park_status", status="error")
            return tool_error(error)
        ctx.step("wildlife.park_status")
        return {"blocks": blocks}

    async def block_bookings(
        date_from: str, date_to: str = "", block_id: str = ""
    ) -> dict[str, Any]:
        """Safari seats booked and still free per block and day, split into partner and citizen
        bookings. Dates are YYYY-MM-DD, at most 14 days. Leave block_id empty for every block."""
        try:
            park = own_park()
            start, end = date_range(date_from, date_to, today=ctx.today)
            block = own_block(block_id) if block_id.strip() else None
            totals: dict[tuple[str, str], dict[str, Any]] = {}
            for day in days(start, end):
                params = {"park": park, "date": day.isoformat()}
                if block:
                    params["block"] = block
                for slot in await gateway("GET", "/internal/wildlife/slots", params=params):
                    key = (slot["block_id"], str(slot["date"]))
                    row = totals.setdefault(
                        key,
                        {
                            "block": block_label(slot["block_id"]),
                            "date": str(slot["date"]),
                            "status": slot["block_status"],
                            "capacity": 0,
                            "booked_partner": 0,
                            "booked_citizen": 0,
                            "free": 0,
                        },
                    )
                    row["capacity"] += slot["capacity"]
                    row["booked_partner"] += slot["booked_partner"]
                    row["booked_citizen"] += slot["booked_citizen"]
                    row["free"] += slot["available_partner"] + slot["available_citizen"]
        except Exception as error:
            ctx.step("wildlife.block_bookings", status="error")
            return tool_error(error)
        detail = f"{block_label(block) if block else 'All blocks'} · {start}"
        ctx.step("wildlife.block_bookings", detail + (f" to {end}" if end != start else ""))
        return {"days": list(totals.values())}

    async def closure_effect(block_id: str, date_from: str, date_to: str = "") -> dict[str, Any]:
        """How many permits a closure of one block would hit, partner and citizen. Use it before
        drafting or when the officer asks who a closure affects."""
        try:
            block = own_block(block_id)
            start, end = date_range(date_from, date_to, today=ctx.today)
            effect = await gateway(
                "GET",
                "/internal/state-changes/effect",
                params={
                    "service": "wildlife",
                    "target": block,
                    "date_from": start.isoformat(),
                    "date_to": end.isoformat(),
                },
            )
        except Exception as error:
            ctx.step("wildlife.closure_effect", status="error")
            return tool_error(error)
        ctx.step("wildlife.closure_effect", f"{block_label(block)} · {start} to {end}")
        return {"block": block_label(block), "from": str(start), "to": str(end), **effect}

    async def pending_refunds() -> dict[str, Any]:
        """Closure refunds in your park waiting for a warden's decision."""
        try:
            park = own_park()
            rows = await gateway("GET", "/internal/wildlife/refunds", params={"status": "pending"})
        except Exception as error:
            ctx.step("wildlife.pending_refunds", status="error")
            return tool_error(error)
        mine = [row for row in rows if in_park(row.get("block_id"), park)]
        ctx.step("wildlife.pending_refunds", str(len(mine)))
        return {
            "count": len(mine),
            "refunds": [
                {
                    "permit_no": row["permit_no"],
                    "block": block_label(row["block_id"]),
                    "reason": row["reason"],
                }
                for row in mine[:20]
            ],
        }

    return [park_status, block_bookings, closure_effect, pending_refunds]
