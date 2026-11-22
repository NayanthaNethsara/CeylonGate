import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams


class WSO2AgentTokenProvider:
    def __init__(
        self,
        *,
        token_url: str,
        client_id: str,
        client_secret: str,
        scope: str,
        resource: str = "",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._token_url = token_url
        self._client_id = client_id
        self._client_secret = client_secret
        self._scope = scope
        self._resource = resource
        self._transport = transport
        self._cached_token: str | None = None
        self._expires_at: float = 0.0
        self._lock = asyncio.Lock()

    async def __call__(self, _readonly_context: Any = None) -> dict[str, str]:
        if not (self._token_url and self._client_id and self._client_secret):
            return {}
        now = time.monotonic()
        if self._cached_token and now < self._expires_at:
            return {"Authorization": f"Bearer {self._cached_token}"}

        async with self._lock:
            now = time.monotonic()
            if self._cached_token and now < self._expires_at:
                return {"Authorization": f"Bearer {self._cached_token}"}
            data: dict[str, str] = {"grant_type": "client_credentials", "scope": self._scope}
            if self._resource:
                data["resource"] = self._resource
            async with httpx.AsyncClient(timeout=10.0, transport=self._transport) as client:
                response = await client.post(
                    self._token_url,
                    data=data,
                    auth=(self._client_id, self._client_secret),
                )
                response.raise_for_status()
                payload = response.json()
            token = str(payload["access_token"])
            expires_in = int(payload.get("expires_in", 300))
            self._cached_token = token
            self._expires_at = time.monotonic() + max(expires_in - 30, 10)
            return {"Authorization": f"Bearer {token}"}


def build_mcp_toolset(
    url: str,
    *,
    bearer_token: str | None = None,
    tool_filter: list[str] | None = None,
    use_mcp_resources: bool = False,
    header_provider: Callable[[Any], Awaitable[dict[str, str]]] | None = None,
) -> McpToolset:
    headers = {"Authorization": f"Bearer {bearer_token}"} if bearer_token else None
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=url,
            headers=headers,
            timeout=30.0,
        ),
        tool_filter=tool_filter,
        use_mcp_resources=use_mcp_resources,
        header_provider=header_provider,
    )
