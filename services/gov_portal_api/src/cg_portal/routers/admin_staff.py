from datetime import datetime
from typing import Annotated, Literal

from cg_common.errors import CGError
from cg_common.events import publish_event
from cg_common.ids import new_id
from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr, Field

from cg_portal.access import Grant, requires
from cg_portal.catalogue import ROLES
from cg_portal.clients import audit
from cg_portal.db import Session
from cg_portal.models import Office, Staff
from cg_portal.repositories import StaffRepository

router = APIRouter(prefix="/admin", tags=["admin staff"])
ManageStaff = Annotated[Grant, Depends(requires("manage_staff"))]


class StaffRow(BaseModel):
    id: str
    name: str
    email: str
    department_id: str
    office_id: str
    office: str
    role: str
    role_label: str
    mfa_enabled: bool
    status: str
    last_active_at: datetime | None
    invited_at: datetime


async def _row(session: Session, staff: Staff) -> StaffRow:
    office = await StaffRepository(session).get_office(staff.office_id)
    return StaffRow(
        id=staff.id,
        name=staff.name,
        email=staff.email,
        department_id=staff.department_id,
        office_id=staff.office_id,
        office=office.name if office else staff.office_id,
        role=staff.role,
        role_label=ROLES[staff.role][0],
        mfa_enabled=staff.mfa_enabled,
        status=staff.status,
        last_active_at=staff.last_active_at,
        invited_at=staff.invited_at,
    )


@router.get("/staff", response_model=list[StaffRow])
async def list_staff(
    grant: ManageStaff, session: Session, department: str | None = None, search: str | None = None
) -> list[StaffRow]:
    scoped_department = grant.staff.department_id if grant.scope_rule != "all" else department
    rows = await StaffRepository(session).list_staff(department_id=scoped_department, search=search)
    return [await _row(session, staff) for staff in rows]


class InviteIn(BaseModel):
    name: str = Field(min_length=2)
    email: EmailStr
    office_id: str
    role: Literal[
        "warden",
        "immigration_officer",
        "railways_supervisor",
        "dept_admin",
        "platform_admin",
        "auditor",
    ]


async def _office(session: Session, grant: Grant, office_id: str) -> Office:
    office = await StaffRepository(session).get_office(office_id)
    if office is None:
        raise CGError("NOT_FOUND", "Office not found")
    grant.require_department(office.department_id)
    return office


def _check_role(grant: Grant, role: str) -> None:
    if grant.scope_rule != "all" and role in ("platform_admin", "auditor", "dept_admin"):
        raise CGError("FORBIDDEN", "Only a platform admin can give this role")


@router.post("/staff", response_model=StaffRow, status_code=201)
async def invite(body: InviteIn, grant: ManageStaff, session: Session) -> StaffRow:
    repo = StaffRepository(session)
    office = await _office(session, grant, body.office_id)
    _check_role(grant, body.role)
    if await repo.get_by_email(body.email.lower()):
        raise CGError("CONFLICT", "A staff account with this email exists")
    staff = Staff(
        id=new_id("stf"),
        name=body.name,
        email=body.email.lower(),
        department_id=office.department_id,
        office_id=office.id,
        role=body.role,
        status="invited",
    )
    repo.add_staff(staff)
    await repo.commit()
    await audit(grant.staff, "staff.invited", staff.id, {"role": staff.role})
    await publish_event("staff.invited", {"staff_id": staff.id, "by": grant.staff.id})
    return await _row(session, staff)


class StaffPatch(BaseModel):
    role: str | None = None
    office_id: str | None = None
    status: Literal["active", "suspended"] | None = None


@router.patch("/staff/{staff_id}", response_model=StaffRow)
async def update_staff(
    staff_id: str, body: StaffPatch, grant: ManageStaff, session: Session
) -> StaffRow:
    repo = StaffRepository(session)
    staff = await repo.get_by_id(staff_id)
    if staff is None:
        raise CGError("NOT_FOUND", "Staff member not found")
    grant.require_department(staff.department_id)
    if staff.id == grant.staff.id and body.status == "suspended":
        raise CGError("FORBIDDEN", "You cannot suspend your own account")
    if body.role:
        if body.role not in ROLES:
            raise CGError("VALIDATION_ERROR", "Unknown role")
        _check_role(grant, body.role)
        staff.role = body.role
    if body.office_id:
        office = await _office(session, grant, body.office_id)
        staff.office_id = office.id
        staff.department_id = office.department_id
    if body.status:
        staff.status = body.status
    await repo.commit()
    await audit(grant.staff, "staff.updated", staff.id, body.model_dump(exclude_none=True))
    return await _row(session, staff)


class RoleTable(BaseModel):
    roles: list[dict[str, str]]
    permissions: list[dict[str, str | None]]
    departments: list[dict[str, str]]
    offices: list[dict[str, str]]


@router.get("/roles", response_model=RoleTable)
async def roles(_grant: ManageStaff, session: Session) -> RoleTable:
    repo = StaffRepository(session)
    return RoleTable(
        roles=[
            {"role": role.role, "label": role.label, "description": role.description}
            for role in await repo.list_roles()
        ],
        permissions=[
            {
                "role": row.role,
                "permission": row.permission,
                "scope_rule": row.scope_rule,
                "qualifier": row.qualifier,
            }
            for row in await repo.list_role_permissions()
        ],
        departments=[
            {"id": department.id, "name": department.name}
            for department in await repo.list_departments()
        ],
        offices=[
            {"id": office.id, "department_id": office.department_id, "name": office.name}
            for office in await repo.list_offices()
        ],
    )
