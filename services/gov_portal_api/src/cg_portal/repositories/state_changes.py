from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.models import Staff, StateChange


class StateChangeRepository:
    """Async SQLAlchemy ORM repository for command-box and manual field updates."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, change_id: str) -> StateChange | None:
        return await self.session.get(StateChange, change_id)

    async def list_confirmed_by_department(
        self, department_id: str, limit: int = 20
    ) -> list[StateChange]:
        return list(
            await self.session.scalars(
                select(StateChange)
                .join(Staff, Staff.id == StateChange.officer_id)
                .where(
                    StateChange.status == "confirmed",
                    Staff.department_id == department_id,
                )
                .order_by(StateChange.published_at.desc())
                .limit(limit)
            )
        )

    def add_record(self, record: StateChange) -> None:
        self.session.add(record)

    async def commit(self) -> None:
        await self.session.commit()
