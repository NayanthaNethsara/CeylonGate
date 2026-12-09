"""MCP tools for government officers, served at /internal/mcp.

Only the portal reaches this endpoint, after it signs the officer in; it forwards each call
with the officer's signed identity. Each tool works on its own ministry's systems, so a railway
tool needs a railways officer and a wildlife tool a wildlife officer. Changes go through the same
operations as the staff screens and are audited under the officer's name.
"""

import json
from collections.abc import Awaitable, Callable
from datetime import date
from typing import Annotated, Any, Literal

from cg_common.errors import CGError
from cg_common.internal import IDENTITY_HEADER, Actor, verify_actor
from cg_common.telemetry import current_trace_id
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_http_request
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.db import get_database
from cg_gateway.ministries import railways, wildlife
from cg_gateway.services import operations
from cg_gateway.services.operations import StateChangeIn

mcp = FastMCP(
    "CeylonGate officer tools",
    instructions=(
        "Operations tools for Sri Lanka government officers. Railway tools are for railways "
        "officers and wildlife tools for wildlife officers. Check the effect of a closure or "
        "cancellation before making it, and give a reason; every change is audited under the "
        "officer's name."
    ),
)

Day = Annotated[date, Field(description="Date, YYYY-MM-DD")]
Ministry = Literal["railways", "wildlife"]


def _officer(ministry: Ministry) -> Actor:
    officer = verify_actor(get_http_request().headers.get(IDENTITY_HEADER, ""))
    if officer.kind != "officer" or officer.department != ministry:
        raise CGError("FORBIDDEN", f"{ministry.title()} tools are for {ministry} officers")
    return officer


async def _read(ministry: Ministry, work: Callable[[], Awaitable[Any]]) -> Any:
    try:
        _officer(ministry)
        return await work()
    except CGError as error:
        raise ToolError(json.dumps(error.to_body(current_trace_id()))) from error


async def _change(ministry: Ministry, work: Callable[[AsyncSession, Actor], Awaitable[Any]]) -> Any:
    try:
        officer = _officer(ministry)
        async with get_database().session() as session:
            return await work(session, officer)
    except CGError as error:
        raise ToolError(json.dumps(error.to_body(current_trace_id()))) from error


@mcp.tool(name="railways.summary")
async def railways_summary() -> dict[str, Any]:
    """Today's railway figures: active trains, runs, delays, bookings and fare revenue."""
    return await _read("railways", railways.summary)


@mcp.tool(name="railways.list_runs")
async def list_runs(date_from: Day, date_to: Day, train_no: str | None = None) -> dict[str, Any]:
    """Train runs in a date window with status, capacity, seats left and load factor."""
    runs = await _read(
        "railways",
        lambda: railways.runs(date_from=date_from, date_to=date_to, train_no=train_no),
    )
    return {"runs": runs}


@mcp.tool(name="railways.list_bookings")
async def list_bookings(
    train_no: str | None = None, status: str | None = None, pnr: str | None = None
) -> dict[str, Any]:
    """Railway bookings (PNR, run, seats, fare, channel, status) without traveller details."""
    found = await _read(
        "railways", lambda: railways.bookings(train_no=train_no, status=status, pnr=pnr)
    )
    return {"bookings": found}


@mcp.tool(name="railways.cancellation_effect")
async def cancellation_effect(train_no: str, date_from: Day, date_to: Day) -> dict[str, Any]:
    """The bookings a cancellation of this train over these dates would affect."""
    return await _read(
        "railways", lambda: operations.affected("railways", train_no, date_from, date_to)
    )


@mcp.tool(name="railways.change_train_status")
async def change_train_status(
    train_no: str,
    action: Annotated[
        Literal["cancel_run", "delay_run", "restore_run"],
        Field(description="Cancel, delay or restore the train's runs"),
    ],
    date_from: Day,
    date_to: Day | None = None,
    delay_minutes: Annotated[int, Field(ge=0, le=720)] = 0,
    reason: str | None = None,
) -> dict[str, Any]:
    """Cancel, delay or restore a train over a date window. Affected bookings are returned."""
    change = StateChangeIn(
        service="railways",
        action=action,
        target=train_no,
        from_date=date_from,
        to_date=date_to,
        delay_minutes=delay_minutes,
        reason=reason,
    )
    return await _change(
        "railways", lambda session, officer: operations.change_state(session, officer, change)
    )


@mcp.tool(name="railways.add_carriage")
async def add_carriage(
    run_id: str, seats: Annotated[int, Field(gt=0, le=200)] = 60
) -> dict[str, Any]:
    """Attach an extra carriage to a run; seats are split by the citizen quota."""
    return await _change(
        "railways",
        lambda session, officer: operations.add_carriage(session, officer, run_id, seats),
    )


@mcp.tool(name="wildlife.park_status")
async def park_status(
    park: Annotated[str, Field(description="Park ID: yala, udawalawe, wilpattu or horton")],
    day: Day | None = None,
) -> dict[str, Any]:
    """Whether each block of a national park is open or closed, and why."""
    blocks = await _read("wildlife", lambda: wildlife.park_status(park, day))
    return {"park": park, "blocks": blocks}


@mcp.tool(name="wildlife.search_slots")
async def search_slots(
    park: str | None = None, day: Day | None = None, block: str | None = None
) -> dict[str, Any]:
    """Safari slots with jeeps left, by park, date or block."""
    found = await _read("wildlife", lambda: wildlife.slots(park=park, on=day, block=block))
    return {"slots": found}


@mcp.tool(name="wildlife.closure_effect")
async def closure_effect(block_id: str, date_from: Day, date_to: Day) -> dict[str, Any]:
    """The issued permits a closure of this block over these dates would affect."""
    return await _read(
        "wildlife", lambda: operations.affected("wildlife", block_id, date_from, date_to)
    )


@mcp.tool(name="wildlife.change_block_status")
async def change_block_status(
    block_id: Annotated[str, Field(description="Block ID such as yala-b1")],
    action: Literal["close_block", "open_block"],
    date_from: Day | None = None,
    date_to: Day | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    """Close a block of your park for a date window, or open it again. Affected permits are
    returned."""
    change = StateChangeIn(
        service="wildlife",
        action=action,
        target=block_id,
        from_date=date_from,
        to_date=date_to,
        reason=reason,
    )
    return await _change(
        "wildlife", lambda session, officer: operations.change_state(session, officer, change)
    )


@mcp.tool(name="wildlife.list_refunds")
async def list_refunds(
    status: Literal["pending", "approved", "rejected"] | None = None,
) -> dict[str, Any]:
    """Refund requests for permits on closed blocks."""
    return {"refunds": await _read("wildlife", lambda: wildlife.refunds(status))}


@mcp.tool(name="wildlife.decide_refund")
async def decide_refund(
    refund_id: str,
    status: Literal["approved", "rejected"],
    note: Annotated[
        str | None, Field(description="Why, told to the permit holder; needed to reject")
    ] = None,
) -> dict[str, Any]:
    """Approve or reject a refund request for your park; the decision is recorded under the
    officer's name and the permit holder is told."""
    return await _change(
        "wildlife",
        lambda session, officer: operations.decide_refund(
            session, officer, refund_id, status, note
        ),
    )
