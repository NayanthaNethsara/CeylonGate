from typing import Any

from cg_common.auth import Principal
from cg_common.errors import CGError

from cg_gateway.db import get_database
from cg_gateway.pipeline import ACTIONS, CallContext, run_pipeline
from cg_gateway.tools import TOOL_EXECUTORS, resource_for, simulate


async def invoke_tool(
    name: str,
    params: dict[str, Any],
    principal: Principal | None,
    *,
    consent_id: str | None = None,
    idempotency_key: str | None = None,
    client_ip: str | None = None,
    environment: str = "production",
) -> dict[str, Any]:
    action = ACTIONS.get(name)
    executor = TOOL_EXECUTORS.get(name)
    if action is None or executor is None:
        raise CGError("NOT_FOUND", f"Unknown tool {name}")
    ctx = CallContext(
        principal=principal,
        action=action,
        resource=resource_for(name, params),
        params=dict(params),
        consent_id=consent_id,
        idempotency_key=idempotency_key or params.get("idempotency_key"),
        client_ip=client_ip,
        environment=environment,
    )
    async with get_database().session() as session:
        writes = action.booking or name.endswith(
            ("cancel_booking", "cancel_permit", "rebook_booking", "reschedule_permit")
        )
        sandboxed = environment == "sandbox" and writes
        return await run_pipeline(session, ctx, simulate if sandboxed else executor)
