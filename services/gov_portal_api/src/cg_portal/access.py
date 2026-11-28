import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

from cg_common.auth import Principal
from cg_common.errors import CGError
from cg_common.web import current_principal
from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.catalogue import Permission
from cg_portal.db import session_dependency
from cg_portal.models import RolePermission, Staff

NIC_PATTERN = re.compile(r"^(\d{9}[VX]|\d{12})$")


@dataclass(frozen=True)
class Grant:
    staff: Staff
    scope_rule: str
    qualifier: str | None

    def require_department(self, department_id: str) -> None:
        if self.scope_rule != "all" and self.staff.department_id != department_id:
            raise CGError("FORBIDDEN", "This record belongs to another department")


async def staff_for(session: AsyncSession, principal: Principal) -> Staff:
    if not principal.email:
        raise CGError("FORBIDDEN", "Sign in with your official account")
    staff = await session.scalar(select(Staff).where(Staff.email == principal.email.lower()))
    if staff is None:
        raise CGError("FORBIDDEN", "This account is not a government staff account")
    if staff.status == "suspended":
        raise CGError("FORBIDDEN", "This staff account is suspended")
    if staff.status == "invited":
        staff.status = "active"
        staff.mfa_enabled = True
    staff.last_active_at = datetime.now(UTC)
    await session.commit()
    return staff


async def permissions_for(session: AsyncSession, staff: Staff) -> list[RolePermission]:
    rows = await session.scalars(select(RolePermission).where(RolePermission.role == staff.role))
    return list(rows)


def requires(permission: Permission) -> Callable[..., Awaitable[Grant]]:
    async def dependency(
        principal: Annotated[Principal, Depends(current_principal)],
        session: Annotated[AsyncSession, Depends(session_dependency)],
    ) -> Grant:
        staff = await staff_for(session, principal)
        grant = await session.get(RolePermission, (staff.role, permission))
        if grant is None:
            raise CGError("FORBIDDEN", f"Your role cannot {permission.replace('_', ' ')}")
        return Grant(staff=staff, scope_rule=grant.scope_rule, qualifier=grant.qualifier)

    return dependency


async def current_staff(
    principal: Annotated[Principal, Depends(current_principal)],
    session: Annotated[AsyncSession, Depends(session_dependency)],
) -> Staff:
    return await staff_for(session, principal)


def citizen_nic(principal: Principal) -> str:
    nic = (principal.nic or principal.subject).strip().upper()
    if principal.kind != "user" or not NIC_PATTERN.match(nic):
        raise CGError("FORBIDDEN", "Sign in with your NIC to use citizen services")
    return nic


async def current_citizen(
    principal: Annotated[Principal, Depends(current_principal)],
) -> str:
    return citizen_nic(principal)


CurrentStaff = Annotated[Staff, Depends(current_staff)]
CurrentCitizen = Annotated[str, Depends(current_citizen)]
