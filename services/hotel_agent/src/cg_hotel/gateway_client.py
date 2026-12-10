import asyncio
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import Any

import httpx
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport

from cg_hotel.config import get_settings
from cg_hotel.errors import HotelError

logger = logging.getLogger(__name__)
_transport: httpx.AsyncBaseTransport | None = None
_mcp_client_factory: Any = None


def use_gateway_transport(
    transport: httpx.AsyncBaseTransport | None, mcp_client_factory: Any = None
) -> None:
    global _transport, _mcp_client_factory
    _transport = transport
    _mcp_client_factory = mcp_client_factory
    reset_token_cache()


# The agent's own token, reused until shortly before it expires instead of fetched per call.
_agent_token: tuple[str, float] | None = None
_agent_token_lock = asyncio.Lock()
TOKEN_EARLY_REFRESH_SECONDS = 60


def reset_token_cache() -> None:
    global _agent_token, _agent_token_lock
    _agent_token = None
    _agent_token_lock = asyncio.Lock()


def _expires_at(body: dict[str, Any]) -> float:
    lifetime = body.get("expires_in")
    seconds = float(lifetime) if isinstance(lifetime, int | float) else 300.0
    return time.monotonic() + max(0.0, seconds - TOKEN_EARLY_REFRESH_SECONDS)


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
    if code == "CONSENT_REQUIRED":
        raise HotelError("CONSENT_REQUIRED", message)
    if code == "PARTNER_REVOKED":
        raise HotelError("PARTNER_REVOKED", message)
    raise HotelError("UPSTREAM_ERROR", f"Gateway error ({response.status_code}): {message}")


AGENT_SCOPES = (
    "openid railways:read railways:book wildlife:read wildlife:book "
    "immigration:eta.submit wildlife:group.request"
)
AGENT_SCOPES = (
    "railways:read railways:book wildlife:read wildlife:book "
    "immigration:eta.submit wildlife:group.request"
)


async def _wso2_agent_token(settings: Any) -> dict[str, Any]:
    base_url = settings.wso2_base_url.rstrip("/")
    if not base_url:
        raise HotelError("UPSTREAM_ERROR", "WSO2_BASE_URL is required when AUTH_PROVIDER=wso2")
    client_auth = (settings.client_id, settings.client_secret)
    async with httpx.AsyncClient(timeout=30.0) as client:
        if settings.agent_id and settings.agent_secret:
            init = await client.post(
                f"{base_url}/oauth2/authorize",
                auth=client_auth,
                headers={"Accept": "application/json"},
                data={
                    "response_type": "code",
                    "client_id": settings.client_id,
                    "redirect_uri": settings.agent_redirect_uri,
                    "scope": AGENT_SCOPES,
                    "response_mode": "direct",
                },
            )
            _raise_from_response(init)
            init_data = init.json()
            authenticators = init_data.get("nextStep", {}).get("authenticators", [])
            if not authenticators:
                raise HotelError(
                    "UPSTREAM_ERROR", "Identity server did not return agent authenticator"
                )
            authn = await client.post(
                f"{base_url}/oauth2/authn",
                headers={"Accept": "application/json"},
                json={
                    "flowId": init_data["flowId"],
                    "selectedAuthenticator": {
                        "authenticatorId": authenticators[0]["authenticatorId"],
                        "params": {
                            "username": settings.agent_id,
                            "password": settings.agent_secret,
                        },
                    },
                },
            )
            _raise_from_response(authn)
            code = authn.json().get("authData", {}).get("code")
            if not code:
                raise HotelError("UPSTREAM_ERROR", "Identity server did not return agent auth code")
            token_resp = await client.post(
                f"{base_url}/oauth2/token",
                auth=client_auth,
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": settings.agent_redirect_uri,
                },
            )
            _raise_from_response(token_resp)
            return dict(token_resp.json())

        response = await client.post(
            f"{base_url}/oauth2/token",
            auth=client_auth,
            data={"grant_type": "client_credentials", "scope": AGENT_SCOPES},
        )
        _raise_from_response(response)
        return dict(response.json())


async def agent_token() -> str:
    global _agent_token
    cached = _agent_token
    if cached and cached[1] > time.monotonic():
        return cached[0]
    async with _agent_token_lock:
        cached = _agent_token
        if cached and cached[1] > time.monotonic():
            return cached[0]
        body = await _fetch_agent_token()
        token = str(body["access_token"])
        _agent_token = (token, _expires_at(body))
        return token


async def _fetch_agent_token() -> dict[str, Any]:
    settings = get_settings()
    if settings.auth_provider == "wso2":
        return await _wso2_agent_token(settings)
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
        return dict(response.json())


def _mcp_client(token: str, consent_id: str | None = None) -> Client:
    headers = {"Authorization": f"Bearer {token}"}
    if consent_id:
        headers["X-CG-Consent"] = consent_id
    kwargs: dict[str, Any] = {"headers": headers}
    if _mcp_client_factory is not None:
        kwargs["httpx_client_factory"] = _mcp_client_factory
    mcp_url = f"{get_settings().gateway_url.rstrip('/')}/mcp/"
    return Client(StreamableHttpTransport(mcp_url, **kwargs))


# One MCP session shared by the look-ups of a planning pass: opening a session costs an
# initialize handshake and a fresh connection, which is most of a single call's time.
class _SharedSession:
    def __init__(self, token: str) -> None:
        self.token = token
        self.client: Client | None = None
        self.unavailable = False
        self.lock = asyncio.Lock()

    async def open(self) -> Client | None:
        """The open session, opened by the first call that needs it; None if it cannot open,
        so each call then opens its own and reports its own failure."""
        async with self.lock:
            if self.client is None and not self.unavailable:
                client = _mcp_client(self.token)
                try:
                    await client.__aenter__()
                    self.client = client
                except Exception as error:  # noqa: BLE001 - calls fall back to their own
                    logger.warning("shared MCP session unavailable: %s", repr(error)[:200])
                    self.unavailable = True
            return self.client


_shared_session: ContextVar[_SharedSession | None] = ContextVar(
    "cinnamon_mcp_session", default=None
)


@asynccontextmanager
async def mcp_session(token: str) -> AsyncIterator[None]:
    """Inside this block, call_mcp with this token and no consent reuses one session, also
    from tasks started inside it."""
    shared = _SharedSession(token)
    marker = _shared_session.set(shared)
    try:
        yield
    finally:
        _shared_session.reset(marker)
        if shared.client is not None:
            try:
                await shared.client.__aexit__(None, None, None)
            except Exception as error:  # noqa: BLE001 - the plan is already made
                logger.warning("closing the shared MCP session failed: %s", repr(error)[:200])


async def call_mcp(
    tool: str, args: dict[str, Any], token: str, consent_id: str | None = None
) -> dict[str, Any]:
    shared = _shared_session.get()
    client = (
        await shared.open()
        if shared is not None and shared.token == token and consent_id is None
        else None
    )
    if client is not None:
        result = await client.call_tool(tool, args, raise_on_error=False)
    else:
        async with _mcp_client(token, consent_id) as own:
            result = await own.call_tool(tool, args, raise_on_error=False)
    if result.is_error:
        text = result.content[0].text if result.content else "{}"
        try:
            payload = json.loads(text)
            error = payload.get("error", payload)
            code = error.get("code", "MCP_ERROR")
            msg = error.get("message", text)
            raise HotelError("UPSTREAM_ERROR", f"{code}: {msg}")
        except json.JSONDecodeError as exc:
            raise HotelError("UPSTREAM_ERROR", text) from exc
    return dict(result.structured_content or json.loads(result.content[0].text))


async def create_consent_request(
    purpose: str, items: list[dict[str, Any]], travellers: list[dict[str, str]]
) -> dict[str, Any]:
    """Ask the travellers to approve the items on CeylonGate. The hotel asks as itself."""
    token = await agent_token()
    async with _client() as client:
        response = await client.post(
            "/consents/requests",
            headers={"Authorization": f"Bearer {token}"},
            json={"purpose": purpose, "items": items, "travellers": travellers},
        )
        _raise_from_response(response)
        return dict(response.json())


async def read_consent_request(request_id: str, token: str) -> dict[str, Any]:
    async with _client() as client:
        response = await client.get(
            f"/consents/requests/{request_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        _raise_from_response(response)
        return dict(response.json())


async def a2a_send(
    data: dict[str, Any],
    token: str,
    consent_id: str | None = None,
    task_id: str | None = None,
    context_id: str | None = None,
) -> dict[str, Any]:
    message: dict[str, Any] = {
        "messageId": str(uuid.uuid4()),
        "role": "ROLE_USER",
        "parts": [{"data": data}],
    }
    if task_id:
        message["taskId"] = task_id
    if context_id:
        message["contextId"] = context_id
    headers = {"Authorization": f"Bearer {token}", "A2A-Version": "1.0"}
    if consent_id:
        headers["X-CG-Consent"] = consent_id
    async with _client() as client:
        response = await client.post(
            "/a2a/sovereign",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": str(uuid.uuid4()),
                "method": "SendMessage",
                "params": {"message": message},
            },
        )
        _raise_from_response(response)
        payload = dict(response.json())
    if "error" in payload:
        raise HotelError("UPSTREAM_ERROR", str(payload["error"].get("message", "A2A error")))
    return payload


async def a2a_get_task(task_id: str, token: str) -> dict[str, Any]:
    async with _client() as client:
        response = await client.post(
            "/a2a/sovereign",
            headers={"Authorization": f"Bearer {token}", "A2A-Version": "1.0"},
            json={
                "jsonrpc": "2.0",
                "id": str(uuid.uuid4()),
                "method": "GetTask",
                "params": {"id": task_id},
            },
        )
        _raise_from_response(response)
        payload = dict(response.json())
    if "error" in payload:
        raise HotelError("UPSTREAM_ERROR", str(payload["error"].get("message", "A2A error")))
    return payload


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
) -> AsyncIterator[tuple[str | None, dict[str, Any]]]:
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
