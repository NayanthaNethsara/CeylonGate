"""Which live events a staff member may see on the portal's event stream.

Each event type names who may see it. An event type that is not listed here is hidden from
everyone, so a new event stays private until someone decides who should see it.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from cg_portal.catalogue import Permission
from cg_portal.models import RolePermission, Staff

CASE_QUALIFIER = {"eta_application": "eta", "group_permit_request": "permits"}


@dataclass(frozen=True)
class Viewer:
    department: str
    grants: dict[str, RolePermission]

    @classmethod
    def of(cls, staff: Staff, grants: list[RolePermission]) -> "Viewer":
        return cls(staff.department_id, {grant.permission: grant for grant in grants})

    def can(self, *permissions: Permission) -> bool:
        return any(permission in self.grants for permission in permissions)

    @property
    def oversees_all(self) -> bool:
        """Platform-wide oversight: auditors and anyone reading every department's audit log."""
        grant = self.grants.get("read_audit")
        return grant is not None and grant.scope_rule == "all"


Rule = Callable[[Viewer, dict[str, Any]], bool]


def _service(data: dict[str, Any]) -> str:
    return str(data.get("service") or str(data.get("action", "")).split(".")[0])


def _everyone(_viewer: Viewer, _data: dict[str, Any]) -> bool:
    return True


def _own_service(viewer: Viewer, data: dict[str, Any]) -> bool:
    return viewer.oversees_all or viewer.department == _service(data)


def _capacity(viewer: Viewer, _data: dict[str, Any]) -> bool:
    return viewer.oversees_all or viewer.can("approve_capacity")


def _case(viewer: Viewer, data: dict[str, Any]) -> bool:
    grant = viewer.grants.get("decide_case")
    qualifier = CASE_QUALIFIER.get(str(data.get("skill")))
    return viewer.oversees_all or (grant is not None and grant.qualifier == qualifier)


def _partners(viewer: Viewer, _data: dict[str, Any]) -> bool:
    return viewer.oversees_all or viewer.can("manage_partners")


def _policy(viewer: Viewer, _data: dict[str, Any]) -> bool:
    return viewer.oversees_all or viewer.can("propose_policy_change", "approve_policy_change")


def _staff(viewer: Viewer, _data: dict[str, Any]) -> bool:
    return viewer.can("manage_staff")


RULES: dict[str, Rule] = {
    # Operational conditions that partners also see.
    "state.changed": _everyone,
    "service.paused": _everyone,
    "service.resumed": _everyone,
    "task.done": _everyone,
    # Bookings belong to their ministry.
    "booking.created": _own_service,
    "booking.cancelled": _own_service,
    "booking.rebooked": _own_service,
    "booking.rescheduled": _own_service,
    # A partner asked for a closure refund; the wildlife department decides it.
    "refund.requested": _own_service,
    "suggestion.created": _capacity,
    "suggestion.decided": _capacity,
    "case.updated": _case,
    "partner.applied": _partners,
    "partner.approved": _partners,
    "partner.revoked": _partners,
    "credential.created": _partners,
    "credential.revoked": _partners,
    "consent.requested": _partners,
    "policy.proposed": _policy,
    "policy.approved": _policy,
    "policy.effective": _policy,
    "staff.invited": _staff,
    # Platform-wide traffic, money and citizen consent: oversight only.
    "meter.recorded": _partners,
    "call.refused": _partners,
    "consent.granted": _partners,
    "consent.denied": _partners,
    "consent.withdrawn_all": lambda viewer, _data: viewer.oversees_all,
    "audit.appended": _partners,
}


def visible_to_staff(viewer: Viewer, event: dict[str, Any]) -> bool:
    rule = RULES.get(str(event.get("type")))
    return rule is not None and rule(viewer, event.get("data") or {})
