from datetime import date
from typing import Annotated, Any, Literal

from fastmcp import FastMCP
from pydantic import Field

from cg_sandboxes.db import get_database
from cg_sandboxes.routers.wildlife import (
    BlockStatusIn,
    PermitRescheduleIn,
    RefundDecisionIn,
    affected_permits,
    decide_refund,
    list_parks,
    list_refunds,
    park_status,
    reschedule_permit,
    search_slots,
    set_block_status,
)

mcp = FastMCP(
    "Sri Lanka Wildlife Operations",
    instructions=(
        "Internal MCP server for Department of Wildlife Conservation staff and AI assistants. "
        "Inspect national parks, open or close blocks, check affected permits, reschedule permits, "
        "and review refund requests."
    ),
)


@mcp.tool(name="wildlife.ops.list_parks")
async def tool_list_parks() -> dict[str, Any]:
    """List all national parks with district, LKR fees, highlights, and open block counts."""
    async with get_database().session() as session:
        parks = await list_parks(session)
        return {"parks": [park.model_dump(mode="json") for park in parks]}


@mcp.tool(name="wildlife.ops.park_status")
async def tool_park_status(
    park: Annotated[
        str, Field(description="Park ID such as yala, udawalawe, wilpattu, horton")
    ] = "yala",
    date_str: Annotated[str | None, Field(description="Optional YYYY-MM-DD date")] = None,
) -> dict[str, Any]:
    """Check open/closed status of every block in a national park."""
    day = date.fromisoformat(date_str) if date_str else None
    async with get_database().session() as session:
        blocks = await park_status(park, session, date=day)
        return {"park": park, "blocks": [block.model_dump(mode="json") for block in blocks]}


@mcp.tool(name="wildlife.ops.set_block_status")
async def tool_set_block_status(
    block_id: Annotated[str, Field(description="Block ID such as yala-b2")],
    status: Annotated[Literal["open", "closed"], Field(description="New block status")],
    closed_from: Annotated[str | None, Field(description="YYYY-MM-DD start of closure")] = None,
    closed_to: Annotated[str | None, Field(description="YYYY-MM-DD end of closure")] = None,
    reason: Annotated[str | None, Field(description="Operational reason for closure")] = None,
) -> dict[str, Any]:
    """Open or close a wildlife park block for a date range."""
    body = BlockStatusIn(
        status=status,
        closed_from=date.fromisoformat(closed_from) if closed_from else None,
        closed_to=date.fromisoformat(closed_to) if closed_to else None,
        reason=reason,
    )
    async with get_database().session() as session:
        result = await set_block_status(block_id, body, session)
        return result.model_dump(mode="json")


@mcp.tool(name="wildlife.ops.search_slots")
async def tool_search_slots(
    park: Annotated[str, Field(description="Park ID")] = "yala",
    date_str: Annotated[str | None, Field(description="Optional YYYY-MM-DD date")] = None,
    block: Annotated[str | None, Field(description="Optional block ID")] = None,
) -> dict[str, Any]:
    """Search safari slots and jeep availability across a park."""
    day = date.fromisoformat(date_str) if date_str else None
    async with get_database().session() as session:
        slots = await search_slots(session, park=park, date=day, block=block)
        return {"slots": [slot.model_dump(mode="json") for slot in slots]}


@mcp.tool(name="wildlife.ops.affected_permits")
async def tool_affected_permits(
    block_id: Annotated[str, Field(description="Block ID")],
    date_from: Annotated[str, Field(description="Start YYYY-MM-DD")],
    date_to: Annotated[str, Field(description="End YYYY-MM-DD")],
) -> dict[str, Any]:
    """Count issued permits affected by a block closure."""
    async with get_database().session() as session:
        result = await affected_permits(
            session, block_id, date.fromisoformat(date_from), date.fromisoformat(date_to)
        )
        return result.model_dump(mode="json")


@mcp.tool(name="wildlife.ops.reschedule_permit")
async def tool_reschedule_permit(
    permit_no: Annotated[str, Field(description="Permit number")],
    new_slot_id: Annotated[str, Field(description="Target open slot_id")],
) -> dict[str, Any]:
    """Reschedule an issued safari permit onto another open slot."""
    async with get_database().session() as session:
        result = await reschedule_permit(
            permit_no, PermitRescheduleIn(new_slot_id=new_slot_id), session
        )
        return result.model_dump(mode="json")


@mcp.tool(name="wildlife.ops.list_refunds")
async def tool_list_refunds(
    status: Annotated[str | None, Field(description="Optional status filter")] = None,
) -> dict[str, Any]:
    """List wildlife permit refund requests."""
    async with get_database().session() as session:
        refunds = await list_refunds(session, status=status)
        return {"refunds": [refund.model_dump(mode="json") for refund in refunds]}


@mcp.tool(name="wildlife.ops.decide_refund")
async def tool_decide_refund(
    refund_id: Annotated[str, Field(description="Refund ID")],
    status: Annotated[Literal["approved", "rejected"], Field(description="Decision")],
    approved_by: Annotated[str, Field(description="Officer ID or name")] = "ai-warden",
) -> dict[str, Any]:
    """Approve or reject a wildlife permit refund request."""
    async with get_database().session() as session:
        result = await decide_refund(
            refund_id, RefundDecisionIn(status=status, approved_by=approved_by), session
        )
        return result.model_dump(mode="json")
