import hashlib
import time
from collections import defaultdict, deque

from ceylongate_core import ActorContext
from sqlalchemy.ext.asyncio import AsyncSession

from gov_mcp_gateway.db.models import AuditLog
from gov_mcp_gateway.repositories import create_audit_log

B2B_TRANSACTION_FEE_LKR = 50
FREE_TIER_FEE_LKR = 0


class GovernanceError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def compute_fee_lkr(actor: ActorContext, is_billable: bool) -> int:
    if is_billable and actor.is_delegated:
        return B2B_TRANSACTION_FEE_LKR
    return FREE_TIER_FEE_LKR


def hash_identity(raw_identifier: str) -> str:
    normalized = raw_identifier.strip().upper().encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()[:16]


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int = 5, window_seconds: int = 60) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self._window_seconds
        bucket = self._buckets[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self._max_requests:
            raise GovernanceError(429, "Anti-scalping rate limit exceeded")
        bucket.append(now)

    def reset(self) -> None:
        self._buckets.clear()


default_rate_limiter = SlidingWindowRateLimiter()


async def record_audit(
    session: AsyncSession,
    actor: ActorContext,
    *,
    action: str,
    resource: str,
    scope_used: str,
    fee_lkr: int,
    status: str = "ALLOWED",
    detail: str | None = None,
) -> AuditLog:
    return await create_audit_log(
        session,
        subject=actor.subject,
        actor_agent_id=actor.actor_agent_id,
        actor_type=actor.actor_type,
        client_id=actor.client_id,
        action=action,
        resource=resource,
        scope_used=scope_used,
        fee_lkr=fee_lkr,
        status=status,
        detail=detail,
    )
