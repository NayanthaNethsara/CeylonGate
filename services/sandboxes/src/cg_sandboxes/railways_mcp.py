import hmac
import json
from datetime import date, time
from typing import Annotated, Any, Literal

from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.telemetry import current_trace_id
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import BaseModel, Field
from starlette.types import ASGIApp, Receive, Scope, Send

from cg_sandboxes import railways_ops as ops
from cg_sandboxes.db import get_database
from cg_sandboxes.railways_ops import (
    BookingIn,
    RunGenerateIn,
    TrainCreateIn,
    TrainStatusIn,
    TrainUpdateIn,
    TravelClass,
)

mcp = FastMCP(
    "Sri Lanka Railways Operations",
    instructions=(
        "Internal operations MCP server for Sri Lanka Railways. Manage trains, schedules, "
        "fares, run generation, delays/cancellations, extra carriages, station counter bookings, "
        "and PNR check-ins."
    ),
)


class RequireInternalToken:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {key.decode().lower(): value.decode() for key, value in scope["headers"]}
        token = headers.get("x-internal-token", "")
        if hmac.compare_digest(token, get_settings().internal_service_token):
            await self.app(scope, receive, send)
            return
        body = json.dumps(
            {
                "error": {
                    "code": "UNAUTHENTICATED",
                    "message": "Internal token required",
                    "trace_id": None,
                }
            }
        ).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})


def _serialize(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [_serialize(item) for item in value]
    return value


async def _run(fn: Any) -> Any:
    try:
        async with get_database().session() as session:
            return _serialize(await fn(session))
    except CGError as error:
        raise ToolError(json.dumps(error.to_body(current_trace_id()))) from error


@mcp.tool(name="railways.ops.summary")
async def summary() -> dict[str, Any]:
    """Get live Sri Lanka Railways operational KPIs, delays, bookings, and fare revenue."""
    return await _run(lambda session: ops.operations_summary(session))


@mcp.tool(name="railways.ops.list_trains")
async def list_trains(include_inactive: bool = False) -> list[dict[str, Any]]:
    """List configured Sri Lanka Railways trains, routes, stops, timetables, and fares."""
    return await _run(lambda session: ops.list_trains(session, include_inactive=include_inactive))


@mcp.tool(name="railways.ops.create_train")
async def create_train(
    train_no: Annotated[str, Field(pattern=r"^\d{4}$", description="4-digit train number")],
    name: str,
    origin: str,
    destination: str,
    depart_time: Annotated[str, Field(description="Departure time HH:MM")],
    arrive_time: Annotated[str, Field(description="Arrival time HH:MM")],
    classes: list[TravelClass],
    stops: list[str] | None = None,
    fares_lkr: dict[TravelClass, int] | None = None,
) -> dict[str, Any]:
    """Add a new train service and seed 21 days of bookable runs."""
    body = TrainCreateIn(
        train_no=train_no,
        name=name,
        origin=origin,
        destination=destination,
        stops=stops,
        depart_time=time.fromisoformat(depart_time),
        arrive_time=time.fromisoformat(arrive_time),
        classes=classes,
        fares_lkr=fares_lkr,
    )
    return await _run(lambda session: ops.create_train(session, body))


@mcp.tool(name="railways.ops.update_train")
async def update_train(
    train_no: str,
    name: str | None = None,
    origin: str | None = None,
    destination: str | None = None,
    stops: list[str] | None = None,
    depart_time: str | None = None,
    arrive_time: str | None = None,
    fares_lkr: dict[TravelClass, int] | None = None,
) -> dict[str, Any]:
    """Update a train's name, route, stops, timetable, or class fares (LKR)."""
    body = TrainUpdateIn(
        name=name,
        origin=origin,
        destination=destination,
        stops=stops,
        depart_time=time.fromisoformat(depart_time) if depart_time else None,
        arrive_time=time.fromisoformat(arrive_time) if arrive_time else None,
        fares_lkr=fares_lkr,
    )
    return await _run(lambda session: ops.update_train(session, train_no, body))


@mcp.tool(name="railways.ops.generate_runs")
async def generate_runs(
    date_from: Annotated[str, Field(description="Start ISO date YYYY-MM-DD")],
    date_to: Annotated[str, Field(description="End ISO date YYYY-MM-DD")],
    train_no: str | None = None,
) -> dict[str, Any]:
    """Generate missing daily runs across a date window for one train or all active trains."""
    body = RunGenerateIn(
        train_no=train_no,
        date_from=date.fromisoformat(date_from),
        date_to=date.fromisoformat(date_to),
    )
    return await _run(lambda session: ops.generate_runs(session, body))


@mcp.tool(name="railways.ops.set_train_status")
async def set_train_status(
    train_no: str,
    status: Literal["running", "delayed", "cancelled"],
    date_from: Annotated[str, Field(description="Start ISO date YYYY-MM-DD")],
    date_to: Annotated[str, Field(description="End ISO date YYYY-MM-DD")],
    delay_minutes: int = 0,
    reason: str | None = None,
) -> dict[str, Any]:
    """Mark a train running, delayed, or cancelled over a date window."""
    body = TrainStatusIn(
        status=status,
        date_from=date.fromisoformat(date_from),
        date_to=date.fromisoformat(date_to),
        delay_minutes=delay_minutes,
        reason=reason,
    )
    return await _run(lambda session: ops.set_train_status(session, train_no, body))


@mcp.tool(name="railways.ops.add_carriage")
async def add_carriage(
    run_id: str, seats: Annotated[int, Field(gt=0, le=200)] = 60
) -> dict[str, Any]:
    """Attach an extra carriage to a run, splitting seats by the citizen quota ratio."""
    return await _run(lambda session: ops.add_carriage(session, run_id, seats))


@mcp.tool(name="railways.ops.list_bookings")
async def list_bookings(
    train_no: str | None = None,
    status: str | None = None,
    channel: str | None = None,
    pnr: str | None = None,
) -> list[dict[str, Any]]:
    """List railway bookings (PNR, coach, seats, fare, channel, status) without traveller PII."""
    return await _run(
        lambda session: ops.list_bookings(
            session, train_no=train_no, status=status, channel=channel, pnr=pnr
        )
    )


@mcp.tool(name="railways.ops.create_counter_booking")
async def create_counter_booking(
    run_id: str, seats: Annotated[int, Field(ge=1, le=12)] = 1, passenger_ref: str = "COUNTER"
) -> dict[str, Any]:
    """Issue a station-counter booking with automatic coach, seat numbers, and fare in LKR."""
    body = BookingIn(
        run_id=run_id,
        travellers=[f"{passenger_ref}-{idx + 1}" for idx in range(seats)],
        channel="counter",
    )
    return await _run(lambda session: ops.create_booking(session, body))


@mcp.tool(name="railways.ops.checkin_booking")
async def checkin_booking(pnr: str) -> dict[str, Any]:
    """Verify and check in a booked PNR at the station gate."""
    return await _run(lambda session: ops.checkin_booking(session, pnr))


@mcp.tool(name="railways.ops.rebook_booking")
async def rebook_booking(pnr: str, new_run_id: str) -> dict[str, Any]:
    """Move an existing booked PNR onto another running train run."""
    return await _run(lambda session: ops.rebook_booking(session, pnr, new_run_id))


@mcp.tool(name="railways.ops.cancel_booking")
async def cancel_booking(pnr: str) -> dict[str, Any]:
    """Cancel a railway PNR and release reserved seats back to the run."""
    return await _run(lambda session: ops.cancel_booking(session, pnr))
