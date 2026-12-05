from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sandboxes.models import Eta, Traveller, VisitHistory, WatchlistEntry


class ImmigrationRepository:
    """Async SQLAlchemy ORM repository for travellers, visit history, watchlist, and ETAs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_traveller(self, passport_no: str) -> Traveller | None:
        return await self.session.get(Traveller, passport_no)

    async def list_visit_history(self, passport_no: str) -> list[VisitHistory]:
        return list(
            await self.session.scalars(
                select(VisitHistory)
                .where(VisitHistory.passport_no == passport_no)
                .order_by(VisitHistory.entry_date)
            )
        )

    async def get_watchlist_entry(self, passport_no: str) -> WatchlistEntry | None:
        return await self.session.get(WatchlistEntry, passport_no)

    def add_eta(self, eta: Eta) -> None:
        self.session.add(eta)

    async def commit(self) -> None:
        await self.session.commit()
