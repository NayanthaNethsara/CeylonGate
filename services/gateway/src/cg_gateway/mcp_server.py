import json
from typing import Annotated, Any, Literal

from cg_common.auth import Principal, verify_token
from cg_common.errors import CGError
from cg_common.telemetry import current_trace_id
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_http_request
from pydantic import Field

from cg_gateway.invoke import invoke_tool

mcp = FastMCP(
    "CeylonGate public services",
    instructions=(
        "Sri Lanka government services for approved partner agents. Read park and train status "
        "before booking. Bookings need the guest's consent: send X-CG-Consent with the consent ID "
        "and use the traveller tokens from that consent, never passport numbers."
    ),
)

Travellers = Annotated[
    list[str], Field(description="Traveller tokens from the guest's consent, one per person")
]


async def _principal() -> Principal | None:
    request = get_http_request()
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    try:
        return await verify_token(header.split(" ", 1)[1].strip())
    except CGError:
        return None


async def _run(name: str, params: dict[str, Any]) -> dict[str, Any]:
    request = get_http_request()
    try:
        return await invoke_tool(
            name,
            {key: value for key, value in params.items() if value is not None},
            await _principal(),
            consent_id=request.headers.get("x-cg-consent"),
            idempotency_key=request.headers.get("idempotency-key"),
            client_ip=request.client.host if request.client else None,
            environment=request.headers.get("x-cg-environment", "production"),
        )
    except CGError as error:
        raise ToolError(json.dumps(error.to_body(current_trace_id()))) from error


@mcp.tool(name="railways.search_trains")
async def search_trains(
    origin: Annotated[str, Field(description="Departure station, for example Kandy")],
    destination: Annotated[str, Field(description="Arrival station, for example Ella")],
    date: Annotated[str, Field(description="Travel date, YYYY-MM-DD")],
    pax: Annotated[int, Field(ge=1, le=12, description="Number of people travelling")] = 1,
    travel_class: Annotated[
        Literal["first", "second", "observation"] | None,
        Field(description="Seat class, or leave empty for all classes"),
    ] = None,
) -> dict[str, Any]:
    """Find train runs and how many seats you can book on each."""
    return await _run(
        "railways.search_trains",
        {
            "origin": origin,
            "destination": destination,
            "date": date,
            "pax": pax,
            "class": travel_class,
        },
    )


@mcp.tool(name="railways.book_seats")
async def book_seats(
    run_id: Annotated[str, Field(description="run_id from railways.search_trains")],
    travellers: Travellers,
    idempotency_key: Annotated[
        str | None, Field(description="Unique key so a retry never books twice")
    ] = None,
) -> dict[str, Any]:
    """Book one seat per traveller on a train run. Needs the guest's consent."""
    return await _run(
        "railways.book_seats",
        {"run_id": run_id, "travellers": travellers, "idempotency_key": idempotency_key},
    )


@mcp.tool(name="railways.cancel_booking")
async def cancel_booking(
    booking_id: Annotated[str, Field(description="booking_id returned by railways.book_seats")],
) -> dict[str, Any]:
    """Cancel a train booking you made for the guest."""
    return await _run("railways.cancel_booking", {"booking_id": booking_id})


@mcp.tool(name="railways.rebook_booking")
async def rebook_booking(
    booking_id: Annotated[str, Field(description="booking_id returned by railways.book_seats")],
    new_run_id: Annotated[str, Field(description="Target run_id from railways.search_trains")],
) -> dict[str, Any]:
    """Move an existing train booking onto another running train run."""
    return await _run(
        "railways.rebook_booking", {"booking_id": booking_id, "new_run_id": new_run_id}
    )


@mcp.tool(name="railways.get_train_schedule")
async def get_train_schedule(
    train_no: Annotated[str, Field(description="4-digit train number such as 1005")],
) -> dict[str, Any]:
    """Get a train's full route stops, fares in LKR, and upcoming 7-day departure runs."""
    return await _run("railways.get_train_schedule", {"train_no": train_no})


@mcp.tool(name="railways.get_booking")
async def get_booking(
    booking_id: Annotated[str, Field(description="booking_id returned by railways.book_seats")],
) -> dict[str, Any]:
    """Inspect ticket coach, seat numbers, fare, check-in state, and live train status."""
    return await _run("railways.get_booking", {"booking_id": booking_id})


@mcp.tool(name="wildlife.list_parks")
async def list_parks() -> dict[str, Any]:
    """List Sri Lankan national parks with district, LKR fees, highlights, and open block counts."""
    return await _run("wildlife.list_parks", {})


@mcp.tool(name="wildlife.get_park_status")
async def get_park_status(
    park: Annotated[str, Field(description="Park ID, for example yala")] = "yala",
    date: Annotated[str | None, Field(description="Date to check, YYYY-MM-DD")] = None,
) -> dict[str, Any]:
    """Live park blocks: open or closed, the closure dates and the reason."""
    return await _run("wildlife.get_park_status", {"park": park, "date": date})


@mcp.tool(name="wildlife.search_slots")
async def search_slots(
    date: Annotated[str, Field(description="Safari date, YYYY-MM-DD")],
    park: Annotated[str, Field(description="Park ID, for example yala")] = "yala",
    pax: Annotated[int, Field(ge=1, le=6, description="People in the jeep")] = 1,
    block: Annotated[str | None, Field(description="Block ID such as yala-b5, or empty")] = None,
) -> dict[str, Any]:
    """Find safari slots and how many jeeps you can book. Closed blocks show zero."""
    return await _run(
        "wildlife.search_slots", {"park": park, "date": date, "pax": pax, "block": block}
    )


@mcp.tool(name="wildlife.book_permit")
async def book_permit(
    slot_id: Annotated[str, Field(description="slot_id from wildlife.search_slots")],
    pax: Annotated[int, Field(ge=1, le=6, description="People in the jeep")],
    travellers: Travellers,
    idempotency_key: Annotated[
        str | None, Field(description="Unique key so a retry never books twice")
    ] = None,
) -> dict[str, Any]:
    """Book a safari permit (one jeep) for the guest. Needs the guest's consent."""
    return await _run(
        "wildlife.book_permit",
        {
            "slot_id": slot_id,
            "pax": pax,
            "travellers": travellers,
            "idempotency_key": idempotency_key,
        },
    )


@mcp.tool(name="wildlife.get_permit")
async def get_permit(
    permit_no: Annotated[str, Field(description="permit_no returned by wildlife.book_permit")],
) -> dict[str, Any]:
    """Inspect a safari permit's park, block status, date, session, pax, and fee in LKR."""
    return await _run("wildlife.get_permit", {"permit_no": permit_no})


@mcp.tool(name="wildlife.reschedule_permit")
async def reschedule_permit(
    permit_no: Annotated[str, Field(description="permit_no returned by wildlife.book_permit")],
    new_slot_id: Annotated[
        str, Field(description="Target open slot_id from wildlife.search_slots")
    ],
) -> dict[str, Any]:
    """Reschedule an issued safari permit onto another open slot."""
    return await _run(
        "wildlife.reschedule_permit", {"permit_no": permit_no, "new_slot_id": new_slot_id}
    )


@mcp.tool(name="wildlife.cancel_permit")
async def cancel_permit(
    permit_no: Annotated[str, Field(description="permit_no returned by wildlife.book_permit")],
) -> dict[str, Any]:
    """Cancel a safari permit you booked for the guest."""
    return await _run("wildlife.cancel_permit", {"permit_no": permit_no})


@mcp.tool(name="wildlife.request_closure_refund")
async def request_closure_refund(
    permit_no: Annotated[str, Field(description="permit_no returned by wildlife.book_permit")],
    reason: Annotated[
        str, Field(description="Short reason, e.g. the closure notice", max_length=300)
    ] = "Block closed on the permit date",
) -> dict[str, Any]:
    """Ask for a refund on a permit you booked whose block a warden closed on its date. A warden
    decides; the result arrives as a signed refund.decided webhook."""
    return await _run("wildlife.request_closure_refund", {"permit_no": permit_no, "reason": reason})
