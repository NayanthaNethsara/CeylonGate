from dataclasses import dataclass, field
from typing import Any

from cg_common.auth import Principal

from cg_gateway.models import Consent, Partner, PartnerCredential


@dataclass(frozen=True)
class Action:
    name: str
    service: str
    scope: str
    needs_consent: bool = False
    booking: bool = False
    writes: bool = False
    billed_on_completion: bool = False
    event: str | None = None


ACTIONS: dict[str, Action] = {
    action.name: action
    for action in (
        Action("railways.search_trains", "railways", "railways:read"),
        Action("railways.get_train_schedule", "railways", "railways:read"),
        Action("railways.get_booking", "railways", "railways:read"),
        Action(
            "railways.book_seats",
            "railways",
            "railways:book",
            needs_consent=True,
            writes=True,
            booking=True,
            event="booking.created",
        ),
        Action(
            "railways.cancel_booking",
            "railways",
            "railways:book",
            needs_consent=True,
            writes=True,
            event="booking.cancelled",
        ),
        Action(
            "railways.rebook_booking",
            "railways",
            "railways:book",
            needs_consent=True,
            writes=True,
            event="booking.rebooked",
        ),
        Action("wildlife.list_parks", "wildlife", "wildlife:read"),
        Action("wildlife.get_park_status", "wildlife", "wildlife:read"),
        Action("wildlife.search_slots", "wildlife", "wildlife:read"),
        Action("wildlife.get_permit", "wildlife", "wildlife:read"),
        Action(
            "wildlife.book_permit",
            "wildlife",
            "wildlife:book",
            needs_consent=True,
            writes=True,
            booking=True,
            event="booking.created",
        ),
        Action(
            "wildlife.reschedule_permit",
            "wildlife",
            "wildlife:book",
            needs_consent=True,
            writes=True,
            event="booking.rescheduled",
        ),
        Action(
            "wildlife.cancel_permit",
            "wildlife",
            "wildlife:book",
            needs_consent=True,
            writes=True,
            event="booking.cancelled",
        ),
        # A refund for a permit on a block a warden closed. The warden decides; the partner
        # hears the decision by signed `refund.decided` webhook.
        Action(
            "wildlife.request_closure_refund",
            "wildlife",
            "wildlife:book",
            writes=True,
            event="refund.requested",
        ),
        Action(
            "immigration.eta_application",
            "immigration_eta",
            "immigration:eta.submit",
            needs_consent=True,
            billed_on_completion=True,
        ),
        Action(
            "wildlife.group_permit_request",
            "wildlife_group",
            "wildlife:group.request",
            needs_consent=True,
            billed_on_completion=True,
        ),
    )
}


@dataclass
class CallContext:
    principal: Principal | None
    action: Action
    resource: str
    params: dict[str, Any]
    consent_id: str | None = None
    idempotency_key: str | None = None
    client_ip: str | None = None
    partner: Partner | None = None
    credential: PartnerCredential | None = None
    consent: Consent | None = None
    # Copied out of the consent row, so a refusal can still audit it after the rollback.
    consent_user_ref: str | None = None
    consent_item: int | None = None
    traveller_ids: list[str] = field(default_factory=list)
    traveller_refs: list[str] = field(default_factory=list)
    billable: bool = True
    environment: str = "production"

    @property
    def channel(self) -> str:
        return self.principal.channel if self.principal else "partner"

    @property
    def partner_id(self) -> str | None:
        return self.principal.partner_id if self.principal else None

    @property
    def on_behalf_of(self) -> str | None:
        """The citizen the call acts for: the OBO subject, else whoever approved the consent."""
        if self.principal is not None and self.principal.user_ref:
            return self.principal.user_ref
        return self.consent_user_ref

    @property
    def actor(self) -> tuple[str, str]:
        if self.principal is None:
            return "unknown", "anonymous"
        if self.channel == "citizen":
            if self.principal.assisted_by:
                return "officer", self.principal.assisted_by
            return "user", self.principal.user_ref or self.principal.subject
        return "partner_agent", self.principal.partner_id or self.principal.subject
