from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sandboxes.models import QuotaSetting, Run, Slot


class QuotaRepository:
    """Async SQLAlchemy ORM repository for sandbox quota settings, runs, and slots."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_setting(self, key: str) -> QuotaSetting | None:
        return await self.session.get(QuotaSetting, key)

    def add_setting(self, setting: QuotaSetting) -> None:
        self.session.add(setting)

    async def list_runs_from(self, from_date: date) -> list[Run]:
        return list(await self.session.scalars(select(Run).where(Run.date >= from_date)))

    async def list_slots_from(self, from_date: date) -> list[Slot]:
        return list(await self.session.scalars(select(Slot).where(Slot.date >= from_date)))

    async def commit(self) -> None:
        await self.session.commit()
