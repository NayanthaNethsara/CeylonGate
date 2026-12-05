from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.models import PolicyChange, PolicyValue


class PolicyRepository:
    """Async SQLAlchemy ORM repository for policy values and scheduled policy changes."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_changes_ordered(self) -> list[PolicyChange]:
        return list(
            await self.session.scalars(
                select(PolicyChange).order_by(PolicyChange.proposed_at.desc())
            )
        )

    async def get_change(self, change_id: str) -> PolicyChange | None:
        return await self.session.get(PolicyChange, change_id)

    def add_change(self, change: PolicyChange) -> None:
        self.session.add(change)

    async def get_value(self, key: str) -> PolicyValue | None:
        return await self.session.get(PolicyValue, key)

    async def commit(self) -> None:
        await self.session.commit()
