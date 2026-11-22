from typing import Any

from fastmcp import FastMCP

from gov_mcp_gateway.auth import execute_mcp_call
from gov_mcp_gateway.services import (
    check_eta_status as check_eta_status_service,
)
from gov_mcp_gateway.services import (
    update_park_block,
)

internal_mcp = FastMCP("CeylonGate Internal MCP")


@internal_mcp.tool
async def update_park_block_status(
    block_code: str,
    status: str,
    reason: str | None = None,
    reopens_at: str | None = None,
) -> dict[str, Any]:
    return await execute_mcp_call(
        required_scope="mcp:update_park_status",
        action="update_park_block_status",
        resource=f"wildlife:{block_code}",
        handler=lambda session, actor: update_park_block(
            session,
            actor,
            block_code=block_code,
            status=status,
            reason=reason,
            reopens_at=reopens_at,
        ),
    )


@internal_mcp.tool
async def check_eta_status(passport_number: str) -> dict[str, Any]:
    return await execute_mcp_call(
        required_scope="mcp:check_eta",
        action="check_eta_status",
        resource="immigration:eta",
        handler=lambda session, actor: check_eta_status_service(
            session,
            actor,
            passport_number=passport_number,
        ),
    )
