from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.models import Partner, WebhookDelivery


class WebhookRepository:
    """Async SQLAlchemy ORM repository for partner webhook deliveries."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_partner(self, partner_id: str) -> Partner | None:
        return await self.session.get(Partner, partner_id)

    async def get_delivery(self, delivery_id: str) -> WebhookDelivery | None:
        return await self.session.get(WebhookDelivery, delivery_id)

    async def list_partner_deliveries(
        self, partner_id: str, limit: int = 20
    ) -> list[WebhookDelivery]:
        return list(
            await self.session.scalars(
                select(WebhookDelivery)
                .where(WebhookDelivery.partner_id == partner_id)
                .order_by(WebhookDelivery.delivered_at.desc())
                .limit(limit)
            )
        )

    async def list_retrying_deliveries(self, limit: int = 100) -> list[WebhookDelivery]:
        return list(
            await self.session.scalars(
                select(WebhookDelivery)
                .where(WebhookDelivery.status == "retrying")
                .order_by(WebhookDelivery.next_retry_at)
                .limit(limit)
            )
        )

    def add_delivery(self, delivery: WebhookDelivery) -> None:
        self.session.add(delivery)

    async def commit(self) -> None:
        await self.session.commit()
