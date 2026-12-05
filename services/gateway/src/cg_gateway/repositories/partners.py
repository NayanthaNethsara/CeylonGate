from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.models import (
    A2ARoute,
    AuditEntry,
    Booking,
    Consent,
    MeterEvent,
    Partner,
    PartnerApplication,
    PartnerCredential,
    PartnerUser,
    ServiceEntry,
)


class PartnerRepository:
    """Async SQLAlchemy ORM repository for partner accounts, onboarding, usage, and keys."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def add_application(self, application: PartnerApplication) -> None:
        self.session.add(application)

    async def list_applications(self, status: str | None = None) -> list[PartnerApplication]:
        query = select(PartnerApplication).order_by(PartnerApplication.created_at)
        if status:
            query = query.where(PartnerApplication.status == status)
        return list(await self.session.scalars(query))

    async def get_application(self, application_id: str) -> PartnerApplication | None:
        return await self.session.get(PartnerApplication, application_id)

    async def get_user_by_email(self, email: str) -> PartnerUser | None:
        return await self.session.scalar(select(PartnerUser).where(PartnerUser.email == email))

    async def list_user_ids(self, partner_id: str) -> list[str]:
        return list(
            await self.session.scalars(
                select(PartnerUser.id).where(PartnerUser.partner_id == partner_id)
            )
        )

    async def get_partner(self, partner_id: str) -> Partner | None:
        return await self.session.get(Partner, partner_id)

    def add_partner(self, partner: Partner) -> None:
        self.session.add(partner)

    async def list_partners_ordered(self) -> list[Partner]:
        return list(await self.session.scalars(select(Partner).order_by(Partner.name)))

    async def count_calls_by_partner_since(self, since: datetime) -> dict[str | None, int]:
        rows = (
            await self.session.execute(
                select(MeterEvent.partner_id, func.count())
                .where(MeterEvent.created_at >= since)
                .group_by(MeterEvent.partner_id)
            )
        ).all()
        return {partner_id: int(count) for partner_id, count in rows}

    async def sum_fees_by_partner_since(self, since: datetime) -> dict[str | None, int]:
        rows = (
            await self.session.execute(
                select(MeterEvent.partner_id, func.sum(MeterEvent.fee_lkr))
                .where(MeterEvent.created_at >= since)
                .group_by(MeterEvent.partner_id)
            )
        ).all()
        return {partner_id: int(total or 0) for partner_id, total in rows}

    async def list_active_consents_for_partner(self, partner_id: str) -> list[Consent]:
        return list(
            await self.session.scalars(
                select(Consent).where(
                    Consent.partner_id == partner_id, Consent.revoked_at.is_(None)
                )
            )
        )

    async def count_bookings_since(self, partner_id: str, since: datetime) -> int:
        return int(
            await self.session.scalar(
                select(func.count())
                .select_from(Booking)
                .where(Booking.partner_id == partner_id, Booking.created_at >= since)
            )
            or 0
        )

    async def count_completed_routes(self, partner_id: str) -> int:
        return int(
            await self.session.scalar(
                select(func.count())
                .select_from(A2ARoute)
                .where(
                    A2ARoute.partner_id == partner_id,
                    A2ARoute.status.in_(["completed", "rejected"]),
                )
            )
            or 0
        )

    async def count_open_routes(self, partner_id: str) -> int:
        return int(
            await self.session.scalar(
                select(func.count())
                .select_from(A2ARoute)
                .where(
                    A2ARoute.partner_id == partner_id,
                    A2ARoute.status.not_in(["completed", "rejected"]),
                )
            )
            or 0
        )

    async def sum_fees_since(self, partner_id: str, since: datetime) -> int:
        return int(
            await self.session.scalar(
                select(func.coalesce(func.sum(MeterEvent.fee_lkr), 0)).where(
                    MeterEvent.partner_id == partner_id, MeterEvent.created_at >= since
                )
            )
            or 0
        )

    async def list_billing_summary(
        self, partner_id: str, since: datetime
    ) -> list[tuple[str, int, int, int]]:
        rows = await self.session.execute(
            select(
                MeterEvent.action,
                func.count(),
                func.max(MeterEvent.fee_lkr),
                func.sum(MeterEvent.fee_lkr),
            )
            .where(MeterEvent.partner_id == partner_id, MeterEvent.created_at >= since)
            .group_by(MeterEvent.action)
        )
        return [
            (action, int(count), int(unit or 0), int(total or 0))
            for action, count, unit, total in rows.all()
        ]

    async def list_routes(self, partner_id: str) -> list[A2ARoute]:
        return list(
            await self.session.scalars(
                select(A2ARoute)
                .where(A2ARoute.partner_id == partner_id)
                .order_by(A2ARoute.created_at.desc())
            )
        )

    async def list_services(self) -> list[ServiceEntry]:
        return list(await self.session.scalars(select(ServiceEntry)))

    async def list_services_ordered(self) -> list[ServiceEntry]:
        return list(
            await self.session.scalars(select(ServiceEntry).order_by(ServiceEntry.service_id))
        )

    async def get_service(self, service_id: str) -> ServiceEntry | None:
        return await self.session.get(ServiceEntry, service_id)

    async def list_credentials(self, partner_id: str) -> list[PartnerCredential]:
        return list(
            await self.session.scalars(
                select(PartnerCredential)
                .where(PartnerCredential.partner_id == partner_id)
                .order_by(PartnerCredential.created_at)
            )
        )

    async def get_credential(self, key_id: str) -> PartnerCredential | None:
        return await self.session.get(PartnerCredential, key_id)

    async def get_credential_by_client_id(self, client_id: str) -> PartnerCredential | None:
        return await self.session.scalar(
            select(PartnerCredential).where(PartnerCredential.client_id == client_id)
        )

    def add_credential(self, key: PartnerCredential) -> None:
        self.session.add(key)

    async def list_credential_activity(
        self, user_ids: list[str], limit: int = 20
    ) -> list[AuditEntry]:
        if not user_ids:
            return []
        return list(
            await self.session.scalars(
                select(AuditEntry)
                .where(AuditEntry.actor_id.in_(user_ids), AuditEntry.action.like("credential.%"))
                .order_by(AuditEntry.seq.desc())
                .limit(limit)
            )
        )

    async def commit(self) -> None:
        await self.session.commit()
