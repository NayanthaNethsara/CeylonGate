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

    async def list_conversation(self, conversation_id: str, officer_id: str) -> list[StateChange]:
        return list(
            await self.session.scalars(
                select(StateChange)
                .where(
                    StateChange.conversation_id == conversation_id,
                    StateChange.officer_id == officer_id,
                )
                .order_by(StateChange.created_at, StateChange.id)
            )
        )

    async def list_recent_by_officer(self, officer_id: str, limit: int = 300) -> list[StateChange]:
        """The officer's recent conversation messages, newest first."""
        return list(
            await self.session.scalars(
                select(StateChange)
                .where(
                    StateChange.officer_id == officer_id,
                    StateChange.conversation_id.is_not(None),
                )
                .order_by(StateChange.created_at.desc())
                .limit(limit)
            )
        )

    async def officer_names(self, officer_ids: set[str]) -> dict[str, str]:
        if not officer_ids:
            return {}
        rows = await self.session.execute(
            select(Staff.id, Staff.name).where(Staff.id.in_(officer_ids))
        )
        return dict(rows.tuples().all())

    def add_record(self, record: StateChange) -> None:
        self.session.add(record)

    async def commit(self) -> None:
        await self.session.commit()
