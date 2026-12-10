"""Request guards for the Cinnamon concierge API: rate limits, a body size cap and security
headers. Every limit lives in memory with a fixed ceiling on the number of keys, so a flood
of new callers cannot grow it without bound."""

import math
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from threading import Lock

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from cg_hotel.config import get_settings
from cg_hotel.errors import HotelError

MAX_KEYS = 20_000
MAX_BODY_BYTES = 64 * 1024
MAX_SIGNED_BODY_BYTES = 256 * 1024


@dataclass
class _Bucket:
    tokens: float
    updated: float


class RateLimiter:
    """Token buckets keyed by caller. The least recently seen keys go first when full."""

    def __init__(self, max_keys: int = MAX_KEYS) -> None:
        self._buckets: OrderedDict[str, _Bucket] = OrderedDict()
        self._max_keys = max_keys
        self._lock = Lock()

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def take(self, key: str, capacity: int, per_seconds: float) -> float:
        """Spend one token. Returns 0 when allowed, else the seconds until one is free."""
        now = time.monotonic()
        rate = capacity / per_seconds
        with self._lock:
            bucket = self._buckets.pop(key, None) or _Bucket(float(capacity), now)
            bucket.tokens = min(float(capacity), bucket.tokens + (now - bucket.updated) * rate)
            bucket.updated = now
            self._buckets[key] = bucket
            while len(self._buckets) > self._max_keys:
                self._buckets.popitem(last=False)
            if bucket.tokens < 1.0:
                return (1.0 - bucket.tokens) / rate
            bucket.tokens -= 1.0
            return 0.0

    def peek(self, key: str, capacity: int, per_seconds: float) -> float:
        """Like take, without spending: 0 when a token is free, else the seconds to wait."""
        now = time.monotonic()
        rate = capacity / per_seconds
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                return 0.0
            tokens = min(float(capacity), bucket.tokens + (now - bucket.updated) * rate)
            return 0.0 if tokens >= 1.0 else (1.0 - tokens) / rate


limiter = RateLimiter()


@dataclass(frozen=True)
class Rule:
    name: str
    capacity: int
    per_seconds: float


# Per client address, before any token is read. The first matching prefix wins.
IP_RULES: list[tuple[str, Rule]] = [
    ("/api/concierge/demo-login", Rule("demo-login", 10, 60)),
    ("/webhooks/", Rule("webhook", 120, 60)),
    ("/a2a", Rule("a2a", 120, 60)),
    ("/.well-known/", Rule("card", 60, 60)),
    ("/api/", Rule("api", 240, 60)),
]

# Per signed-in guest, by route group.
GUEST_RULES = {
    "chat": Rule("chat", 20, 60),
    "book": Rule("book", 6, 60),
    "refund": Rule("refund", 6, 60),
    "read": Rule("read", 120, 60),
    "ride": Rule("ride", 10, 60),
    "agent": Rule("agent", 12, 60),
}


def client_address(request: Request) -> str:
    # uvicorn --proxy-headers already rewrites client.host from trusted proxies only.
    return request.client.host if request.client else "unknown"


def _rate_limited(retry_after: float) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "RATE_LIMITED",
                "message": "Too many requests. Please wait a moment and try again.",
                "trace_id": None,
            }
        },
        headers={"Retry-After": str(max(1, math.ceil(retry_after)))},
    )


def enforce_guest(group: str, subject: str) -> None:
    rule = GUEST_RULES[group]
    wait = limiter.take(f"guest:{rule.name}:{subject}", rule.capacity, rule.per_seconds)
    if wait:
        raise HotelError("RATE_LIMITED", "Too many requests. Please wait a moment and try again.")


# Wrong demo passwords, per client address: a few tries, then a cool-off.
LOGIN_FAILURES = Rule("login-failure", 5, 15 * 60)


def _failure_key(address: str) -> str:
    return f"ip:{LOGIN_FAILURES.name}:{address}"


def check_login_lockout(address: str) -> None:
    if limiter.peek(_failure_key(address), LOGIN_FAILURES.capacity, LOGIN_FAILURES.per_seconds):
        raise HotelError("RATE_LIMITED", "Too many failed sign-ins. Try again in a few minutes.")


def record_login_failure(address: str) -> None:
    limiter.take(_failure_key(address), LOGIN_FAILURES.capacity, LOGIN_FAILURES.per_seconds)


def _security_headers(response: Response, path: str, production: bool) -> None:
    headers = response.headers
    headers.setdefault("X-Content-Type-Options", "nosniff")
    headers.setdefault("X-Frame-Options", "DENY")
    headers.setdefault("Referrer-Policy", "no-referrer")
    headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    headers.setdefault("Cross-Origin-Resource-Policy", "same-site")
    headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if not path.startswith(("/docs", "/redoc")):
        headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
    if path.startswith("/api/"):
        headers.setdefault("Cache-Control", "no-store")
    if production:
        headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains")


class GuardMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        path = request.url.path
        if request.method in ("POST", "PUT", "PATCH"):
            cap = (
                MAX_SIGNED_BODY_BYTES if path.startswith(("/webhooks/", "/a2a")) else MAX_BODY_BYTES
            )
            declared = request.headers.get("content-length")
            if declared is None and "chunked" in request.headers.get("transfer-encoding", ""):
                return JSONResponse(
                    status_code=411,
                    content={
                        "error": {
                            "code": "LENGTH_REQUIRED",
                            "message": "Send a Content-Length header",
                            "trace_id": None,
                        }
                    },
                )
            if declared is not None and (not declared.isdigit() or int(declared) > cap):
                return JSONResponse(
                    status_code=413,
                    content={
                        "error": {
                            "code": "PAYLOAD_TOO_LARGE",
                            "message": "Request body is too large",
                            "trace_id": None,
                        }
                    },
                )
        if request.method != "OPTIONS":
            rule = next((rule for prefix, rule in IP_RULES if path.startswith(prefix)), None)
            if rule is not None:
                key = f"ip:{rule.name}:{client_address(request)}"
                wait = limiter.take(key, rule.capacity, rule.per_seconds)
                if wait:
                    response: Response = _rate_limited(wait)
                    _security_headers(response, path, get_settings().app_env == "production")
                    return response
        response = await call_next(request)
        _security_headers(response, path, get_settings().app_env == "production")
        return response
