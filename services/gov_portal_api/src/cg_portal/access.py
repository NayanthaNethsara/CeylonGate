import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

from cg_common.auth import Principal
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.internal import Actor
from cg_common.parks import park_for_office, park_office
from cg_common.web import current_principal
from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.catalogue import Permission
from cg_portal.db import Session
from cg_portal.models import RolePermission, Staff

NIC_PATTERN = re.compile(r"^(\d{9}[VX]|\d{12})$")


def officer(staff: Staff) -> Actor:
    """The identity the portal signs when an officer acts through another service."""
    return Actor(
        kind="officer",
        id=staff.id,
        role=staff.role,
        department=staff.department_id,
        office=staff.office_id,
    )


def citizen(nic: str, *, assisted_by: str | None = None) -> Actor:
    return Actor(kind="citizen", id=nic, assisted_by=assisted_by)


@dataclass(frozen=True)
class Grant:
    staff: Staff
    scope_rule: str
    qualifier: str | None

    @property
    def actor(self) -> Actor:
        return officer(self.staff)

    def require_department(self, department_id: str) -> None:
        if self.scope_rule != "all" and self.staff.department_id != department_id:
            raise CGError("FORBIDDEN", "This record belongs to another department")

    def require_office(self, office_id: str) -> None:
        if self.scope_rule != "all" and self.staff.office_id != office_id:
            raise CGError("FORBIDDEN", "This record belongs to another office")

    def require_block(self, block_id: str) -> None:
        """Only the office that runs a park may act on its blocks."""
        self.require_office(park_office(block_id))

    def require_wildlife(self) -> None:
        if self.staff.department_id != "wildlife":
            raise CGError("FORBIDDEN", "Park records are for wildlife staff only")

    @property
    def park(self) -> str:
        """The park this officer's office runs."""
        return staff_park(self.staff)


def staff_park(staff: Staff) -> str:
    park = park_for_office(staff.office_id)
    if park is None:
        raise CGError("FORBIDDEN", "Your office does not run a national park")
    return park


def used_mfa(principal: Principal) -> bool:
    methods = {item.strip() for item in get_settings().staff_mfa_methods.lower().split(",")}
    return bool(principal.auth_methods & methods)


async def staff_for(session: AsyncSession, principal: Principal) -> Staff:
    if not principal.email or not principal.email_verified:
        raise CGError("FORBIDDEN", "Sign in with your verified official account")
    staff = await session.scalar(select(Staff).where(Staff.email == principal.email))
    if staff is None:
        raise CGError("FORBIDDEN", "This account is not a government staff account")
    if staff.status == "suspended":
        raise CGError("FORBIDDEN", "This staff account is suspended")
    staff_client_id = get_settings().wso2_staff_client_id
    if staff_client_id and not principal.issued_to(staff_client_id):
        raise CGError(
            "UNAUTHENTICATED",
            "Staff must sign in through the Government staff portal with an authenticator code",
        )
    if get_settings().staff_mfa_required and not used_mfa(principal):
        raise CGError("UNAUTHENTICATED", "Staff must sign in with an authenticator code")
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
        session: Session,
    ) -> Grant:
        staff = await staff_for(session, principal)
        grant = await session.get(RolePermission, (staff.role, permission))
        if grant is None:
            raise CGError("FORBIDDEN", f"Your role cannot {permission.replace('_', ' ')}")
        return Grant(staff=staff, scope_rule=grant.scope_rule, qualifier=grant.qualifier)

    return dependency


async def current_staff(
    principal: Annotated[Principal, Depends(current_principal)],
    session: Session,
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
