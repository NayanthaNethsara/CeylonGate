import json
import uuid
from typing import Any

import httpx
from cg_common.config import get_settings
from cg_common.errors import CGError
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport

_transport: httpx.AsyncBaseTransport | None = None
_mcp_client_factory: Any = None


def use_gateway_transport(
    transport: httpx.AsyncBaseTransport | None, mcp_client_factory: Any = None
) -> None:
    global _transport, _mcp_client_factory
    _transport = transport
    _mcp_client_factory = mcp_client_factory


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=get_settings().gateway_url, timeout=30.0, transport=_transport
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
        raise CGError("CONSENT_REQUIRED", message)
    if code == "PARTNER_REVOKED":
        raise CGError("PARTNER_REVOKED", message)
    raise CGError("UPSTREAM_ERROR", f"Gateway error ({response.status_code}): {message}")


AGENT_SCOPES = (
    "openid railways:read railways:book wildlife:read wildlife:book "
    "immigration:eta.submit wildlife:group.request"
)
OBO_SCOPES = (
    "railways:read railways:book wildlife:read wildlife:book "
    "immigration:eta.submit wildlife:group.request"
)


async def _wso2_agent_token(settings: Any) -> str:
    base_url = settings.wso2_base_url.rstrip("/")
    if not base_url:
        raise CGError("UPSTREAM_ERROR", "WSO2_BASE_URL is required when AUTH_PROVIDER=wso2")
    client_auth = (settings.hotel_client_id, settings.hotel_client_secret)
    async with httpx.AsyncClient(timeout=30.0) as client:
        if settings.hotel_agent_id and settings.hotel_agent_secret:
            init = await client.post(
                f"{base_url}/oauth2/authorize",
                auth=client_auth,
                headers={"Accept": "application/json"},
                data={
                    "response_type": "code",
                    "client_id": settings.hotel_client_id,
                    "redirect_uri": settings.hotel_agent_redirect_uri,
                    "scope": AGENT_SCOPES,
                    "response_mode": "direct",
                },
            )
            _raise_from_response(init)
            init_data = init.json()
            authenticators = init_data.get("nextStep", {}).get("authenticators", [])
            if not authenticators:
                raise CGError(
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
                            "username": settings.hotel_agent_id,
                            "password": settings.hotel_agent_secret,
                        },
                    },
                },
            )
            _raise_from_response(authn)
            code = authn.json().get("authData", {}).get("code")
            if not code:
                raise CGError("UPSTREAM_ERROR", "Identity server did not return agent auth code")
            token_resp = await client.post(
                f"{base_url}/oauth2/token",
                auth=client_auth,
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": settings.hotel_agent_redirect_uri,
                },
            )
            _raise_from_response(token_resp)
            return str(token_resp.json()["access_token"])

        response = await client.post(
            f"{base_url}/oauth2/token",
            auth=client_auth,
            data={"grant_type": "client_credentials", "scope": OBO_SCOPES},
        )
        _raise_from_response(response)
        return str(response.json()["access_token"])


async def agent_token() -> str:
    settings = get_settings()
    if settings.auth_provider == "wso2":
        return await _wso2_agent_token(settings)
    async with _client() as client:
        response = await client.post(
            "/local/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "client_id": settings.hotel_client_id,
                "client_secret": settings.hotel_client_secret,
            },
        )
        _raise_from_response(response)
        return str(response.json()["access_token"])


async def obo_token(guest_token: str) -> str:
    settings = get_settings()
    actor = await agent_token()
    if settings.auth_provider == "wso2":
        base_url = settings.wso2_base_url.rstrip("/")
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{base_url}/oauth2/token",
                auth=(settings.hotel_client_id, settings.hotel_client_secret),
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
                    "subject_token": guest_token,
                    "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
                    "actor_token": actor,
                    "actor_token_type": "urn:ietf:params:oauth:token-type:access_token",
                    "requested_token_type": "urn:ietf:params:oauth:token-type:access_token",
                    "scope": OBO_SCOPES,
                },
            )
            _raise_from_response(response)
            return str(response.json()["access_token"])
    async with _client() as client:
        response = await client.post(
            "/local/oauth2/token",
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
                "subject_token": guest_token,
                "actor_token": actor,
            },
        )
        _raise_from_response(response)
        return str(response.json()["access_token"])


async def call_mcp(
    tool: str, args: dict[str, Any], token: str, consent_id: str | None = None
) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"}
    if consent_id:
        headers["X-CG-Consent"] = consent_id
    kwargs: dict[str, Any] = {"headers": headers}
    if _mcp_client_factory is not None:
        kwargs["httpx_client_factory"] = _mcp_client_factory
    mcp_url = f"{get_settings().gateway_url.rstrip('/')}/mcp/"
    async with Client(StreamableHttpTransport(mcp_url, **kwargs)) as client:
        result = await client.call_tool(tool, args, raise_on_error=False)
    if result.is_error:
        text = result.content[0].text if result.content else "{}"
        try:
            payload = json.loads(text)
            error = payload.get("error", payload)
            code = error.get("code", "MCP_ERROR")
            msg = error.get("message", text)
            raise CGError("UPSTREAM_ERROR", f"{code}: {msg}")
        except json.JSONDecodeError as exc:
            raise CGError("UPSTREAM_ERROR", text) from exc
    return dict(result.structured_content or json.loads(result.content[0].text))


async def create_consent_request(
    purpose: str, items: list[dict[str, Any]], travellers: list[dict[str, str]]
) -> dict[str, Any]:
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
        raise CGError("UPSTREAM_ERROR", str(payload["error"].get("message", "A2A error")))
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
        raise CGError("UPSTREAM_ERROR", str(payload["error"].get("message", "A2A error")))
    return payload
