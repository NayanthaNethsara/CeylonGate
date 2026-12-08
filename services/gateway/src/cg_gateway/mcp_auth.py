import json
from typing import Any

from cg_common.auth import verify_token
from cg_common.cache import get_cache
from cg_common.config import get_settings
from cg_common.errors import STATUS_BY_CODE, CGError
from cg_common.internal import IDENTITY_HEADER, TOKEN_HEADER, caller_for, verify_actor
from starlette.types import ASGIApp, Receive, Scope, Send

from cg_gateway.pipeline.checks import require_resource_audience


def resource_metadata_url() -> str:
    return f"{get_settings().public_gateway_url.rstrip('/')}/.well-known/oauth-protected-resource"


async def _refusal(header: str) -> tuple[str, str] | None:
    if not header.lower().startswith("bearer "):
        return "invalid_request", "Bearer token required"
    try:
        principal = await verify_token(header.split(" ", 1)[1].strip())
        if principal.kind == "user":
            return "invalid_token", "MCP tools need a partner agent or on-behalf-of token"
        require_resource_audience(principal)
    except CGError as error:
        return "invalid_token", error.message
    return None


def _headers(scope: Scope) -> dict[str, str]:
    return {key.decode().lower(): value.decode() for key, value in scope["headers"]}


async def _refuse(
    send: Send, code: str, message: str, extra: list[tuple[bytes, bytes]] | None = None
) -> None:
    body = json.dumps({"error": {"code": code, "message": message, "trace_id": None}}).encode()
    response_headers: list[tuple[bytes, bytes]] = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode()),
        *(extra or []),
    ]
    start: dict[str, Any] = {
        "type": "http.response.start",
        "status": STATUS_BY_CODE[code],
        "headers": response_headers,
    }
    await send(start)
    await send({"type": "http.response.body", "body": body})


class RequireAgentToken:
    """The public MCP endpoint: a partner agent or on-behalf-of token."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        refusal = await _refusal(_headers(scope).get("authorization", ""))
        if refusal is None:
            await self.app(scope, receive, send)
            return
        client = scope.get("client")
        client_ip = client[0] if client and client[0] else "unknown"
        if not await get_cache().rate_limit_take(f"ip:mcp_auth_fail:{client_ip}", 30, 0.5):
            await _refuse(send, "RATE_LIMITED", "Too many failed authentication attempts")
            return
        code, message = refusal
        challenge = (
            f'Bearer resource_metadata="{resource_metadata_url()}", '
            f'error="{code}", error_description="{message}"'
        )
        await _refuse(send, "UNAUTHENTICATED", message, [(b"www-authenticate", challenge.encode())])


def _officer_refusal(headers: dict[str, str]) -> tuple[str, str] | None:
    caller = caller_for(headers.get(TOKEN_HEADER.lower()))
    if caller is None:
        return "UNAUTHENTICATED", "Internal service token required"
    if caller != "portal":
        return "FORBIDDEN", f"The {caller} service may not call this route"
    identity = headers.get(IDENTITY_HEADER.lower())
    if not identity:
        return "UNAUTHENTICATED", "Acting identity required"
    try:
        actor = verify_actor(identity)
    except CGError as error:
        return error.code, error.message
    if actor.kind != "officer":
        return "FORBIDDEN", "Only an officer may do this"
    return None


class RequireOfficer:
    """The officer MCP endpoint: only the portal may call it, for an officer it signed in."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        refusal = _officer_refusal(_headers(scope))
        if refusal is None:
            await self.app(scope, receive, send)
            return
        await _refuse(send, *refusal)
