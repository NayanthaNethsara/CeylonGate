from collections.abc import Awaitable, Callable, Iterable
from functools import lru_cache
from typing import Annotated

from ceylongate_core import ActorContext, AuthError, TokenVerifier, get_settings
from ceylongate_core.auth import authorize_actor
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache
def get_token_verifier() -> TokenVerifier:
    return TokenVerifier.from_settings(get_settings())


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
