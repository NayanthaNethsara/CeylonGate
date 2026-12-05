import logging
from typing import Any

from cg_common.ids import new_id
from sqlalchemy import select

from cg_portal.citizen_ai.privacy.patterns import (
    INTERNAL_ID_PATTERN,
    NIC_PATTERN,
    PASSPORT_PATTERN,
    PHONE_PATTERN,
)
from cg_portal.db import get_database
from cg_portal.models import CitizenEmailOutbox

logger = logging.getLogger(__name__)


def _scrub(text: str) -> str:
    cleaned = NIC_PATTERN.sub("[REDACTED]", text)
    cleaned = PHONE_PATTERN.sub("[REDACTED]", cleaned)
    cleaned = PASSPORT_PATTERN.sub("[REDACTED]", cleaned)
    cleaned = INTERNAL_ID_PATTERN.sub("[REF]", cleaned)
    return cleaned


def _recipient_for(owner_ref: str) -> str:
    return f"citizen-{owner_ref[:12]}@ceylongate.local"


async def send_mock_email(
    owner_ref: str,
    event_type: str,
    subject: str,
    body: str,
    ref_id: str | None = None,
) -> dict[str, Any]:
    """Persist a redacted email notification into the mock CitizenEmailOutbox."""
    safe_subject = _scrub(subject)[:200]
    safe_body = _scrub(body)
    recipient = _recipient_for(owner_ref)
    email_id = new_id("eml")
    async with get_database().session() as db:
        row = CitizenEmailOutbox(
            id=email_id,
            user_ref=owner_ref,
            recipient_label=recipient,
            subject=safe_subject,
            body=safe_body,
            event_type=event_type,
            ref_id=ref_id,
        )
        db.add(row)
        await db.commit()
    logger.info("Mock email queued [%s] to %s: %s", event_type, recipient, safe_subject)
    return {
        "id": email_id,
        "recipient_label": recipient,
        "subject": safe_subject,
        "body": safe_body,
        "event_type": event_type,
        "ref_id": ref_id,
    }


async def list_mock_emails(owner_ref: str, limit: int = 50) -> list[dict[str, Any]]:
    """List recent mock email notifications for a citizen user_ref."""
    async with get_database().session() as db:
        rows = await db.scalars(
            select(CitizenEmailOutbox)
            .where(CitizenEmailOutbox.user_ref == owner_ref)
            .order_by(CitizenEmailOutbox.created_at.desc())
            .limit(limit)
        )
        return [
            {
                "id": row.id,
                "recipient_label": row.recipient_label,
                "subject": row.subject,
                "body": row.body,
                "event_type": row.event_type,
                "ref_id": row.ref_id,
                "created_at": row.created_at,
            }
            for row in rows
        ]
