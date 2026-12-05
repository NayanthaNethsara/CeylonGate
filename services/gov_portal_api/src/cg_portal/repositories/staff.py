from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.models import Department, Office, Staff


class StaffRepository:
    """Async SQLAlchemy ORM repository for staff, department, and office lookups."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_email(self, email: str) -> Staff | None:
        return await self.session.scalar(select(Staff).where(Staff.email == email))

    async def get_department(self, department_id: str) -> Department | None:
        return await self.session.get(Department, department_id)

    async def get_office(self, office_id: str) -> Office | None:
        return await self.session.get(Office, office_id)
