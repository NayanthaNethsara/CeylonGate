from collections.abc import Awaitable, Callable, Iterable
from contextvars import ContextVar
from functools import lru_cache
from typing import Annotated

from ceylongate_core import ActorContext, AuthError, TokenVerifier, get_settings
from ceylongate_core.auth import authorize_actor
from fastapi import Depends, HTTPException
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastmcp.exceptions import ToolError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.types import ASGIApp, Receive, Scope, Send

from gov_mcp_gateway.db import open_session
from gov_mcp_gateway.services import FREE_TIER_FEE_LKR, GovernanceError, record_audit

bearer_scheme = HTTPBearer(auto_error=False)
current_actor_var: ContextVar[ActorContext | None] = ContextVar("current_actor", default=None)


@lru_cache
def get_token_verifier() -> TokenVerifier:
    return TokenVerifier.from_settings(get_settings())


def get_current_actor() -> ActorContext:
    actor = current_actor_var.get()
    if actor is None:
        raise AuthError(401, "Missing authenticated actor context")
    return actor


def require_auth(
    required_scopes: Iterable[str] = (),
    expected_audience: str | None = None,
    require_delegated_agent: bool = False,
) -> Callable[..., Awaitable[ActorContext]]:
    scopes_tuple = tuple(required_scopes)

    async def verify_request(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
        verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
    ) -> ActorContext:
        if credentials is None or not credentials.credentials:
            raise HTTPException(status_code=401, detail="Missing bearer token")
        try:
            actor = await verifier.verify(
                credentials.credentials,
                expected_audience=expected_audience,
            )
            return authorize_actor(
                actor,
                required_scopes=scopes_tuple,
                require_delegated_agent=require_delegated_agent,
            )
        except AuthError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    return verify_request


class MCPAuthMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        expected_audience: str,
        verifier_getter: Callable[[], TokenVerifier],
    ) -> None:
        self._app = app
        self._expected_audience = expected_audience
        self._verifier_getter = verifier_getter

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        auth_header = ""
        for name, value in scope.get("headers", []):
            if name.lower() == b"authorization":
                auth_header = value.decode("latin1")
                break

        scheme, _, token = auth_header.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            response = JSONResponse(status_code=401, content={"detail": "Missing bearer token"})
            await response(scope, receive, send)
            return

        try:
            actor = await self._verifier_getter().verify(
                token.strip(),
                expected_audience=self._expected_audience,
            )
        except AuthError as exc:
            response = JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
            await response(scope, receive, send)
            return

        token_ctx = current_actor_var.set(actor)
        try:
            await self._app(scope, receive, send)
        finally:
            current_actor_var.reset(token_ctx)


async def execute_mcp_call[T](
    *,
    required_scope: str,
    action: str,
    resource: str,
    handler: Callable[[AsyncSession, ActorContext], Awaitable[T]],
    error_cls: type[Exception] = ToolError,
) -> T:
    actor = get_current_actor()
    try:
        authorize_actor(actor, required_scopes=(required_scope,))
        async with open_session() as session:
            return await handler(session, actor)
    except AuthError as exc:
        async with open_session() as session:
            await record_audit(
                session,
                actor,
                action=action,
                resource=resource,
                scope_used=required_scope,
                fee_lkr=FREE_TIER_FEE_LKR,
                status="DENIED",
                detail=exc.detail,
            )
            await session.commit()
        raise error_cls(exc.detail) from exc
    except GovernanceError as exc:
        raise error_cls(exc.detail) from exc
