from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sandboxes.models import Citizen, CitizenAlert


class CitizenRepository:
    """Async SQLAlchemy ORM repository for sandbox citizens and citizen alerts."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_citizen(self, nic_no: str) -> Citizen | None:
        return await self.session.get(Citizen, nic_no)

    async def list_alerts(
        self, nic_no: str, *, include_acknowledged: bool = False
    ) -> list[CitizenAlert]:
        query = select(CitizenAlert).where(CitizenAlert.nic_no == nic_no)
        if not include_acknowledged:
            query = query.where(CitizenAlert.acknowledged.is_(False))
        return list(await self.session.scalars(query.order_by(CitizenAlert.created_at.desc())))

    def add_alert(self, alert: CitizenAlert) -> None:
        self.session.add(alert)

    async def get_alert(self, alert_id: str) -> CitizenAlert | None:
        return await self.session.get(CitizenAlert, alert_id)

    async def commit(self) -> None:
        await self.session.commit()
