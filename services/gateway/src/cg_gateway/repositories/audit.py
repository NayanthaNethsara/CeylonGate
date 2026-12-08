from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.models import AuditEntry, Booking, Consent, MeterEvent, Partner, WebhookDelivery


class AuditRepository:
    """Async SQLAlchemy ORM repository for audit logs, traces, consents, and bookings."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_entries(
        self,
        *,
        limit: int = 50,
        ascending: bool = False,
        on_behalf_of: str | None = None,
        actor_id: str | None = None,
        actor_ids: str | None = None,
        refused_only: bool = False,
        before_seq: int | None = None,
        actor_types: list[str] | None = None,
        exclude_actions: list[str] | None = None,
    ) -> list[AuditEntry]:
        order = AuditEntry.seq.asc() if ascending else AuditEntry.seq.desc()
        query = select(AuditEntry).order_by(order).limit(min(limit, 500))
        if before_seq is not None:
            query = query.where(AuditEntry.seq < before_seq)
        if actor_types:
            query = query.where(AuditEntry.actor_type.in_(actor_types))
        if exclude_actions:
            query = query.where(AuditEntry.action.not_in(exclude_actions))
        if on_behalf_of:
            query = query.where(AuditEntry.on_behalf_of == on_behalf_of)
        if actor_id:
            query = query.where(AuditEntry.actor_id == actor_id)
        if actor_ids is not None:
            query = query.where(AuditEntry.actor_id.in_(actor_ids.split(",")))
        if refused_only:
            query = query.where(AuditEntry.outcome.like("refused:%"))
        return list(await self.session.scalars(query))

    async def count_entries(
        self, *, since: datetime | None = None, refused_only: bool = False
    ) -> int:
        query = select(func.count()).select_from(AuditEntry)
        if since is not None:
            query = query.where(AuditEntry.ts >= since)
        if refused_only:
            query = query.where(AuditEntry.outcome.like("refused:%"))
        return int(await self.session.scalar(query) or 0)

    async def list_meter_events_since(self, since: datetime) -> list[MeterEvent]:
        return list(
            await self.session.scalars(select(MeterEvent).where(MeterEvent.created_at >= since))
        )

    async def list_consents_with_partner(
        self, *, limit: int = 50, user_ref: str | None = None
    ) -> list[tuple[Consent, str]]:
        query = select(Consent, Partner.name).join(Partner, Partner.id == Consent.partner_id)
        if user_ref:
            query = query.where(Consent.user_ref == user_ref)
        rows = await self.session.execute(
            query.order_by(Consent.created_at.desc()).limit(min(limit, 200))
        )
        return [(consent, name) for consent, name in rows.all()]

    async def get_consent(self, consent_id: str) -> Consent | None:
        return await self.session.get(Consent, consent_id)

    async def list_active_user_consents(self, user_ref: str) -> list[Consent]:
        return list(
            await self.session.scalars(
                select(Consent).where(Consent.user_ref == user_ref, Consent.revoked_at.is_(None))
            )
        )

    async def list_bookings(self, *, user_ref: str | None = None, limit: int = 50) -> list[Booking]:
        query = select(Booking).order_by(Booking.created_at.desc()).limit(min(limit, 200))
        if user_ref:
            query = query.where(Booking.user_ref == user_ref)
        return list(await self.session.scalars(query))

    async def list_bookings_by_ref(self, service: str, sandbox_ref: str) -> list[Booking]:
        return list(
            await self.session.scalars(
                select(Booking).where(
                    Booking.service == service, Booking.sandbox_ref == sandbox_ref
                )
            )
        )

    async def list_audit_by_trace(self, trace_id: str) -> list[AuditEntry]:
        return list(
            await self.session.scalars(
                select(AuditEntry).where(AuditEntry.trace_id == trace_id).order_by(AuditEntry.seq)
            )
        )

    async def list_meter_by_trace(self, trace_id: str) -> list[MeterEvent]:
        return list(
            await self.session.scalars(
                select(MeterEvent)
                .where(MeterEvent.trace_id == trace_id)
                .order_by(MeterEvent.created_at)
            )
        )

    async def list_bookings_by_trace(self, trace_id: str) -> list[Booking]:
        return list(
            await self.session.scalars(
                select(Booking).where(Booking.trace_id == trace_id).order_by(Booking.created_at)
            )
        )

    async def list_webhooks_by_trace(self, trace_id: str) -> list[WebhookDelivery]:
        return list(
            await self.session.scalars(
                select(WebhookDelivery)
                .where(WebhookDelivery.trace_id == trace_id)
                .order_by(WebhookDelivery.delivered_at)
            )
        )
