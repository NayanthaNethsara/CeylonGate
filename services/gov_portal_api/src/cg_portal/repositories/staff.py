from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.models import Department, Office, Role, RolePermission, Staff


class StaffRepository:
    """Async SQLAlchemy ORM repository for staff, department, office, and role lookups."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, staff_id: str) -> Staff | None:
        return await self.session.get(Staff, staff_id)

    async def get_by_email(self, email: str) -> Staff | None:
        return await self.session.scalar(select(Staff).where(Staff.email == email))

    async def list_staff(
        self, *, department_id: str | None = None, search: str | None = None
    ) -> list[Staff]:
        query = select(Staff).order_by(Staff.name)
        if department_id is not None:
            query = query.where(Staff.department_id == department_id)
        if search:
            needle = f"%{search.lower()}%"
            query = query.where(Staff.name.ilike(needle) | Staff.email.ilike(needle))
        return list(await self.session.scalars(query))

    async def list_ids_by_department(self, department_id: str) -> list[str]:
        return list(
            await self.session.scalars(select(Staff.id).where(Staff.department_id == department_id))
        )

    async def list_active_team_with_offices(
        self, department_id: str, *, exclude_staff_id: str
    ) -> list[tuple[Staff, str]]:
        rows = await self.session.execute(
            select(Staff, Office.name)
            .join(Office, Office.id == Staff.office_id)
            .where(
                Staff.department_id == department_id,
                Staff.status == "active",
                Staff.id != exclude_staff_id,
            )
            .order_by(Staff.name)
        )
        return [(member, office) for member, office in rows.all()]

    def add_staff(self, staff: Staff) -> None:
        self.session.add(staff)

    async def get_department(self, department_id: str) -> Department | None:
        return await self.session.get(Department, department_id)

    async def list_departments(self) -> list[Department]:
        return list(await self.session.scalars(select(Department)))

    async def get_office(self, office_id: str) -> Office | None:
        return await self.session.get(Office, office_id)

    async def list_offices(self) -> list[Office]:
        return list(await self.session.scalars(select(Office)))

    async def list_roles(self) -> list[Role]:
        return list(await self.session.scalars(select(Role)))

    async def list_role_permissions(self) -> list[RolePermission]:
        return list(await self.session.scalars(select(RolePermission)))

    async def commit(self) -> None:
        await self.session.commit()
