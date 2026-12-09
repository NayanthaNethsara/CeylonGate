from typing import Any, Literal

from cg_common.auth import issue_local_token
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.web import CurrentPrincipal
from fastapi import APIRouter
from pydantic import BaseModel

from cg_portal import officers
from cg_portal.access import NIC_PATTERN, CurrentStaff, permissions_for, staff_for
from cg_portal.access import citizen as citizen_actor
from cg_portal.catalogue import ROLES
from cg_portal.clients import gateway
from cg_portal.db import Session
from cg_portal.models import Staff
from cg_portal.repositories import StaffRepository

router = APIRouter(tags=["me"])

TOOLS = {
    "warden": [
        "my_work",
        "park_ops",
        "command_box",
        "permit_requests",
        "assist_citizen",
        "my_activity",
    ],
    "immigration_officer": ["my_work", "workbench", "assist_citizen", "my_activity"],
    "railways_supervisor": ["my_work", "command_box", "capacity", "assist_citizen", "my_activity"],
    "dept_admin": ["my_work", "staff", "policies"],
    "platform_admin": ["my_work", "partners", "staff", "policies"],
    "auditor": ["my_work", "oversight"],
}


class PermissionOut(BaseModel):
    permission: str
    scope_rule: str
    qualifier: str | None


class StaffOut(BaseModel):
    id: str
    name: str
    email: str
    role: str
    role_label: str
    department_id: str
    department: str
    office: str


class MeOut(BaseModel):
    kind: Literal["staff", "citizen"]
    staff: StaffOut | None = None
    nic: str | None = None
    name: str | None = None
    permissions: list[PermissionOut] = []
    tools: list[str] = []


async def staff_out(session: Session, staff: Staff) -> StaffOut:
    repo = StaffRepository(session)
    department = await repo.get_department(staff.department_id)
    office = await repo.get_office(staff.office_id)
    return StaffOut(
        id=staff.id,
        name=staff.name,
        email=staff.email,
        role=staff.role,
        role_label=ROLES[staff.role][0],
        department_id=staff.department_id,
        department=department.name if department else staff.department_id,
        office=office.name if office else staff.office_id,
    )


@router.get("/me", response_model=MeOut)
async def me(principal: CurrentPrincipal, session: Session) -> MeOut:
    nic = (principal.nic or principal.subject).strip().upper()
    if NIC_PATTERN.match(nic):
        citizen = await gateway("GET", "/internal/citizen/profile", actor=citizen_actor(nic))
        return MeOut(kind="citizen", nic=nic, name=citizen["name"], tools=["assistant", "bookings"])
    staff = await staff_for(session, principal)
    grants = await permissions_for(session, staff)
    return MeOut(
        kind="staff",
        staff=await staff_out(session, staff),
        permissions=[PermissionOut.model_validate(grant, from_attributes=True) for grant in grants],
        tools=TOOLS[staff.role],
    )


@router.get("/me/permissions", response_model=list[PermissionOut])
async def my_permissions(principal: CurrentPrincipal, session: Session) -> list[PermissionOut]:
    staff = await staff_for(session, principal)
    return [
        PermissionOut.model_validate(grant, from_attributes=True)
        for grant in await permissions_for(session, staff)
    ]


class DemoLoginIn(BaseModel):
    email: str | None = None
    nic: str | None = None


class DemoLoginOut(BaseModel):
    access_token: str
    name: str


@router.get("/me/notifications")
async def my_notifications(staff: CurrentStaff, session: Session) -> list[dict[str, Any]]:
    """Cases that came to this officer: new ones and answers to their questions."""
    return await officers.inbox(session, staff.id)


@router.post("/me/notifications/read", status_code=204)
async def read_my_notifications(staff: CurrentStaff, session: Session) -> None:
    await officers.mark_read(session, staff.id)


@router.post("/auth/demo-login", response_model=DemoLoginOut)
async def demo_login(body: DemoLoginIn, session: Session) -> DemoLoginOut:
    if get_settings().auth_provider != "local":
        raise CGError("NOT_FOUND", "Demo sign-in is only available with AUTH_PROVIDER=local")
    web_app = get_settings().wso2_ceylongate_client_id
    if body.nic:
        nic = body.nic.strip().upper()
        citizen = await gateway("GET", "/internal/citizen/profile", actor=citizen_actor(nic))
        token = issue_local_token(
            nic, lifetime_seconds=3600, name=citizen["name"], nic=nic, azp=web_app
        )
        return DemoLoginOut(access_token=token, name=citizen["name"])
    if body.email:
        email = body.email.strip().lower()
        staff = await StaffRepository(session).get_by_email(email)
        name = staff.name if staff else email
        token = issue_local_token(
            email,
            lifetime_seconds=3600,
            email=email,
            name=name,
            azp=web_app,
            email_verified=True,
            amr=["pwd", "totp"] if staff else ["pwd"],
        )
        return DemoLoginOut(access_token=token, name=name)
    raise CGError("VALIDATION_ERROR", "Send an email or a NIC")
