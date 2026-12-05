import re
from pathlib import Path

import pytest
from cg_portal.catalogue import PERMISSIONS
from cg_portal.event_access import RULES, Viewer, visible_to_staff
from cg_portal.models import RolePermission, Staff


def viewer(role: str, department: str) -> Viewer:
    grants = [
        RolePermission(role=role, permission=permission, scope_rule=rule, qualifier=qualifier)
        for granted_to, permission, rule, qualifier in PERMISSIONS
        if granted_to == role
    ]
    return Viewer.of(Staff(department_id=department), grants)


WARDEN = viewer("warden", "wildlife")
IMMIGRATION = viewer("immigration_officer", "immigration")
RAILWAYS = viewer("railways_supervisor", "railways")
AUDITOR = viewer("auditor", "platform")
ADMIN = viewer("platform_admin", "platform")


def event(event_type: str, **data: object) -> dict:
    return {"type": event_type, "data": data}


@pytest.mark.parametrize(
    ("staff", "item", "visible"),
    [
        (WARDEN, event("state.changed", service="railways"), True),
        (WARDEN, event("booking.created", service="wildlife"), True),
        (WARDEN, event("booking.created", service="railways"), False),
        (WARDEN, event("booking.created", action="railways.book_seats"), False),
        (AUDITOR, event("booking.created", service="railways"), True),
        (RAILWAYS, event("suggestion.created"), True),
        (WARDEN, event("suggestion.created"), False),
        (AUDITOR, event("suggestion.created"), True),
        (AUDITOR, event("staff.invited"), False),
        (WARDEN, event("case.updated", skill="group_permit_request"), True),
        (WARDEN, event("case.updated", skill="eta_application"), False),
        (IMMIGRATION, event("case.updated", skill="eta_application"), True),
        (IMMIGRATION, event("partner.applied"), False),
        (ADMIN, event("partner.applied"), True),
        (AUDITOR, event("meter.recorded"), True),
        (RAILWAYS, event("meter.recorded"), False),
        (ADMIN, event("consent.withdrawn_all"), False),
        (AUDITOR, event("consent.withdrawn_all"), True),
        (RAILWAYS, event("policy.proposed"), False),
        (ADMIN, event("staff.invited"), True),
        (AUDITOR, event("something.new"), False),
    ],
)
def test_staff_see_only_what_their_role_and_department_allow(
    staff: Viewer, item: dict, visible: bool
) -> None:
    assert visible_to_staff(staff, item) is visible


def test_every_event_the_services_publish_has_a_rule() -> None:
    root = Path(__file__).resolve().parents[2] / "services"
    names = set()
    for source in root.rglob("*.py"):
        names |= set(re.findall(r'publish_event\(\s*"([a-z_]+\.[a-z_]+)"', source.read_text()))
        names |= set(re.findall(r'event="([a-z_]+\.[a-z_]+)"', source.read_text()))
        names |= set(re.findall(r'"(service\.(?:paused|resumed))"', source.read_text()))
    assert len(names) > 15
    assert names - set(RULES) == set()
