import json
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport

from cg_ride.config import get_settings
from cg_ride.errors import RideError

AGENT_SCOPES = "railways:read wildlife:read"

_transport: httpx.AsyncBaseTransport | None = None
_mcp_client_factory: Any = None


def use_gateway_transport(
    transport: httpx.AsyncBaseTransport | None, mcp_client_factory: Any = None
) -> None:
    global _transport, _mcp_client_factory
    _transport = transport
    _mcp_client_factory = mcp_client_factory


def _client(timeout: float | None = 30.0) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=get_settings().gateway_url, timeout=timeout, transport=_transport
    )


def _raise_from_response(response: httpx.Response) -> None:
    if response.is_success:
        return
    try:
        error = response.json().get("error", {})
        message = error.get("message") or response.text
        code = error.get("code")
    except ValueError:
        message = response.text
        code = None
    if code == "PARTNER_REVOKED":
        raise RideError("PARTNER_REVOKED", message)
    raise RideError("UPSTREAM_ERROR", f"Gateway error ({response.status_code}): {message}")


UNREACHABLE = "The CeylonGate gateway is not reachable"


async def agent_token() -> str:
    try:
        return await _agent_token()
    except httpx.HTTPError as exc:
        raise RideError("UPSTREAM_ERROR", UNREACHABLE) from exc


async def _agent_token() -> str:
    settings = get_settings()
    if settings.auth_provider == "wso2":
        base_url = settings.wso2_base_url.rstrip("/")
        if not base_url:
            raise RideError("UPSTREAM_ERROR", "RIDE_WSO2_BASE_URL is required with wso2 auth")
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{base_url}/oauth2/token",
                auth=(settings.client_id, settings.client_secret),
                data={"grant_type": "client_credentials", "scope": AGENT_SCOPES},
            )
    else:
        async with _client() as client:
            response = await client.post(
                "/local/oauth2/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": settings.client_id,
                    "client_secret": settings.client_secret,
                },
            )
    _raise_from_response(response)
    return str(response.json()["access_token"])


class GatewayRefusal(RideError):
    def __init__(self, gateway_code: str, message: str) -> None:
        super().__init__("UPSTREAM_ERROR", f"{gateway_code}: {message}")
        self.gateway_code = gateway_code
        self.gateway_message = message


async def call_mcp(tool: str, args: dict[str, Any], token: str) -> dict[str, Any]:
    kwargs: dict[str, Any] = {"headers": {"Authorization": f"Bearer {token}"}}
    if _mcp_client_factory is not None:
        kwargs["httpx_client_factory"] = _mcp_client_factory
    mcp_url = f"{get_settings().gateway_url.rstrip('/')}/mcp/"
    try:
        async with Client(StreamableHttpTransport(mcp_url, **kwargs)) as client:
            result = await client.call_tool(tool, args, raise_on_error=False)
    except httpx.HTTPError as exc:
        raise RideError("UPSTREAM_ERROR", UNREACHABLE) from exc
    if result.is_error:
        text = result.content[0].text if result.content else "{}"
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise RideError("UPSTREAM_ERROR", text) from exc
        error = payload.get("error", payload)
        raise GatewayRefusal(str(error.get("code", "MCP_ERROR")), str(error.get("message", text)))
    return dict(result.structured_content or json.loads(result.content[0].text))


def parse_sse(lines: list[str]) -> tuple[str | None, dict[str, Any] | None]:
    """One SSE frame to (event id, event). The gateway sends the whole event as JSON data."""
    event_id = None
    data_lines = []
    for line in lines:
        if line.startswith("id:"):
            event_id = line[3:].strip()
        elif line.startswith("data:"):
            data_lines.append(line[5:].strip())
    if not data_lines:
        return event_id, None
    try:
        event = json.loads("\n".join(data_lines))
    except json.JSONDecodeError:
        return event_id, None
    return event_id, event if isinstance(event, dict) else None


async def stream_events(
    last_event_id: str | None, on_open: Callable[[], None] | None = None
) -> AsyncIterator[tuple[str | None, dict]]:
    """Public and own events from the gateway's partner stream, with Last-Event-ID resume."""
    headers = {"Authorization": f"Bearer {await agent_token()}"}
    if last_event_id:
        headers["Last-Event-ID"] = last_event_id
    async with _client(timeout=None) as client:
        async with client.stream("GET", "/events", headers=headers) as response:
            if not response.is_success:
                await response.aread()
                _raise_from_response(response)
            if on_open:
                on_open()
            frame: list[str] = []
            async for line in response.aiter_lines():
                if line:
                    frame.append(line)
                    continue
                event_id, event = parse_sse(frame)
                frame = []
                if event is not None:
                    yield event_id, event
