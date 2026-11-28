import json
from typing import Any

from cg_common.auth import verify_token
from cg_common.config import get_settings
from cg_common.errors import CGError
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


class RequireAgentToken:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {key.decode().lower(): value.decode() for key, value in scope["headers"]}
        refusal = await _refusal(headers.get("authorization", ""))
        if refusal is None:
            await self.app(scope, receive, send)
            return
        code, message = refusal
        body = json.dumps(
            {"error": {"code": "UNAUTHENTICATED", "message": message, "trace_id": None}}
        ).encode()
        challenge = (
            f'Bearer resource_metadata="{resource_metadata_url()}", '
            f'error="{code}", error_description="{message}"'
        )
        response_headers: list[tuple[bytes, bytes]] = [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode()),
            (b"www-authenticate", challenge.encode()),
        ]
        start: dict[str, Any] = {
            "type": "http.response.start",
            "status": 401,
            "headers": response_headers,
        }
        await send(start)
        await send({"type": "http.response.body", "body": body})
