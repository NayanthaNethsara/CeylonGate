import json
from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ResourceError

from gov_mcp_gateway.auth import execute_mcp_call
from gov_mcp_gateway.services import (
    book_train_seat as book_train_seat_service,
)
from gov_mcp_gateway.services import (
    issue_wildlife_permit as issue_wildlife_permit_service,
)
from gov_mcp_gateway.services import (
    read_yala_status,
    search_trains,
)

public_mcp = FastMCP("CeylonGate Public MCP")


@public_mcp.resource("gov://wildlife/yala/status", mime_type="application/json")
async def get_yala_status() -> str:
    blocks = await execute_mcp_call(
        required_scope="mcp:read_wildlife",
        action="read_yala_status",
        resource="gov://wildlife/yala/status",
        handler=lambda session, actor: read_yala_status(session, actor),
        error_cls=ResourceError,
    )
    return json.dumps(blocks)


@public_mcp.tool
async def search_train_schedules(
    origin: str | None = None,
    destination: str | None = None,
) -> list[dict[str, Any]]:
    return await execute_mcp_call(
        required_scope="mcp:read_trains",
        action="search_train_schedules",
        resource="railways:schedules",
        handler=lambda session, actor: search_trains(
            session,
            actor,
            origin=origin,
            destination=destination,
        ),
    )


@public_mcp.tool
async def book_train_seat(
    train_code: str,
    travel_date: str,
    passenger_name: str,
    passenger_id: str,
    seat_count: int = 1,
) -> dict[str, Any]:
    return await execute_mcp_call(
        required_scope="mcp:book_train",
        action="book_train_seat",
        resource=f"railways:{train_code}",
        handler=lambda session, actor: book_train_seat_service(
            session,
            actor,
            train_code=train_code,
            travel_date=travel_date,
            passenger_name=passenger_name,
            passenger_id=passenger_id,
            seat_count=seat_count,
        ),
    )


@public_mcp.tool
async def issue_wildlife_permit(
    block_code: str,
    visit_date: str,
    visitor_name: str,
    visitor_id: str,
    visitor_count: int = 1,
) -> dict[str, Any]:
    return await execute_mcp_call(
        required_scope="mcp:issue_permit",
        action="issue_wildlife_permit",
        resource=f"wildlife:{block_code}",
        handler=lambda session, actor: issue_wildlife_permit_service(
            session,
            actor,
            block_code=block_code,
            visit_date=visit_date,
            visitor_name=visitor_name,
            visitor_id=visitor_id,
            visitor_count=visitor_count,
        ),
    )
