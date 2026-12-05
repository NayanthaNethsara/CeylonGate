import json

from cg_common.internal import Caller, caller_for
from starlette.types import ASGIApp, Receive, Scope, Send


class RequireInternalToken:
    """Lets a request through only with the internal token of one of the allowed services."""

    def __init__(self, app: ASGIApp, allowed: tuple[Caller, ...]) -> None:
        self.app = app
        self.allowed = allowed

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {key.decode().lower(): value.decode() for key, value in scope["headers"]}
        if caller_for(headers.get("x-internal-token")) in self.allowed:
            await self.app(scope, receive, send)
            return
        body = json.dumps(
            {
                "error": {
                    "code": "UNAUTHENTICATED",
                    "message": "Internal token required",
                    "trace_id": None,
                }
            }
        ).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
