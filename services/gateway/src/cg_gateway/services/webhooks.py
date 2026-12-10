from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from cg_common.errors import CGError
from cg_common.ids import new_id
from cg_common.signing import canonical_body, detached_signature
from cg_common.telemetry import current_trace_id
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.db import get_database
from cg_gateway.models import Partner, WebhookDelivery
from cg_gateway.repositories import WebhookRepository
from cg_gateway.services.partner_urls import check_partner_url

RETRY_BACKOFF_SECONDS = (30, 120, 600)
WEBHOOK_RETRY_INTERVAL_SECONDS = 15
_webhook_transport: httpx.AsyncBaseTransport | None = None


def use_webhook_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    """Inject a custom httpx transport for webhook delivery tests."""
    global _webhook_transport
    _webhook_transport = transport


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _is_success(status_code: int | None) -> bool:
    return status_code is not None and 200 <= status_code < 300


def _retry_schedule(attempt: int, max_attempts: int, now: datetime) -> tuple[str, datetime | None]:
    if attempt >= max_attempts:
        return "failed", None
    delay = RETRY_BACKOFF_SECONDS[min(max(attempt - 1, 0), len(RETRY_BACKOFF_SECONDS) - 1)]
    return "retrying", now + timedelta(seconds=delay)


async def _send_signed(
    webhook_url: str | None, event_type: str, payload: dict[str, Any]
) -> tuple[int | None, str | None]:
    if not webhook_url:
        return None, "No webhook URL configured"
    try:
        await check_partner_url(webhook_url)
    except CGError as exc:
        return None, exc.message
    body = canonical_body(
        {"type": event_type, "data": payload, "ts": datetime.now(UTC).isoformat()}
    )
    try:
        async with httpx.AsyncClient(timeout=5.0, transport=_webhook_transport) as client:
            response = await client.post(
                webhook_url,
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-CG-Signature": detached_signature(body),
                },
            )
            if 200 <= response.status_code < 300:
                return response.status_code, None
            return response.status_code, f"HTTP {response.status_code}"
    except httpx.HTTPError as exc:
        return None, str(exc) or exc.__class__.__name__


def _apply_attempt_result(
    delivery: WebhookDelivery,
    status_code: int | None,
    error_message: str | None,
    now: datetime,
) -> None:
    delivery.status_code = status_code
    delivery.delivered_at = now
    if _is_success(status_code):
        delivery.status = "delivered"
        delivery.next_retry_at = None
        delivery.last_error = None
        return
    delivery.last_error = error_message or "Delivery failed"
    delivery.status, delivery.next_retry_at = _retry_schedule(
        delivery.attempt, delivery.max_attempts, now
    )


async def deliver_signed(
    session: AsyncSession,
    partner: Partner,
    event_type: str,
    payload: dict[str, Any],
    *,
    commit: bool = True,
) -> WebhookDelivery:
    """Deliver a signed JSON webhook payload to a partner and schedule retries on failure."""
    repo = WebhookRepository(session)
    now = datetime.now(UTC)
    status_code, error_message = await _send_signed(partner.webhook_url, event_type, payload)
    delivery = WebhookDelivery(
        id=new_id("whd"),
        partner_id=partner.id,
        event_type=event_type,
        payload=dict(payload),
        attempt=1,
        max_attempts=4,
        delivered_at=now,
        trace_id=current_trace_id(),
    )
    _apply_attempt_result(delivery, status_code, error_message, now)
    repo.add_delivery(delivery)
    if commit:
        await repo.commit()
    return delivery


def enqueue_signed(
    session: AsyncSession,
    partner: Partner,
    event_type: str,
    payload: dict[str, Any],
) -> WebhookDelivery:
    """Stage a pending webhook delivery in the active transaction for post-commit dispatch."""
    now = datetime.now(UTC)
    delivery = WebhookDelivery(
        id=new_id("whd"),
        partner_id=partner.id,
        event_type=event_type,
        payload=dict(payload),
        status="retrying",
        attempt=0,
        max_attempts=4,
        next_retry_at=now,
        delivered_at=now,
        trace_id=current_trace_id(),
    )
    WebhookRepository(session).add_delivery(delivery)
    return delivery


async def deliver_queued(delivery_id: str) -> None:
    """Attempt initial delivery after the enqueueing transaction commits."""
    async with get_database().session() as session:
        delivery = await session.get(WebhookDelivery, delivery_id)
        if delivery is None or delivery.attempt > 0:
            return
        partner = await session.get(Partner, delivery.partner_id)
        if partner is None or not partner.webhook_url:
            delivery.status = "failed"
            delivery.next_retry_at = None
            delivery.last_error = "No webhook URL configured"
            await session.commit()
            return
        await retry_delivery(session, delivery, partner)


async def retry_delivery(
    session: AsyncSession, delivery: WebhookDelivery, partner: Partner
) -> WebhookDelivery:
    """Retry a webhook delivery immediately and update status and next retry schedule."""
    repo = WebhookRepository(session)
    now = datetime.now(UTC)
    delivery.attempt += 1
    if delivery.attempt > delivery.max_attempts:
        delivery.max_attempts = delivery.attempt
    status_code, error_message = await _send_signed(
        partner.webhook_url, delivery.event_type, dict(delivery.payload or {})
    )
    _apply_attempt_result(delivery, status_code, error_message, now)
    await repo.commit()
    return delivery


async def process_due_webhook_retries(session: AsyncSession) -> int:
    """Process all retrying webhook deliveries whose next_retry_at timestamp is due."""
    repo = WebhookRepository(session)
    now = datetime.now(UTC)
    candidates = await repo.list_retrying_deliveries()
    processed = 0
    for delivery in candidates:
        if delivery.next_retry_at is None or _aware(delivery.next_retry_at) > now:
            continue
        partner = await repo.get_partner(delivery.partner_id)
        if partner is None:
            delivery.status = "failed"
            delivery.next_retry_at = None
            delivery.last_error = "Partner not found"
            await repo.commit()
            continue
        await retry_delivery(session, delivery, partner)
        processed += 1
    return processed
