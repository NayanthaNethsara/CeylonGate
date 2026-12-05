from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.models import A2ARoute


class A2ARouteRepository:
    """Async SQLAlchemy ORM repository for gateway-to-sovereign A2A task routes."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_route(self, task_id: str) -> A2ARoute | None:
        return await self.session.get(A2ARoute, task_id)

    def add_route(self, route: A2ARoute) -> None:
        self.session.add(route)

    async def list_by_owner(self, owner_id: str) -> list[A2ARoute]:
        return list(
            await self.session.scalars(
                select(A2ARoute)
                .where(A2ARoute.partner_id == owner_id)
                .order_by(A2ARoute.created_at.desc())
            )
        )

    async def commit(self) -> None:
        await self.session.commit()
