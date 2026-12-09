from dataclasses import dataclass
from typing import Literal

Permission = Literal[
    "publish_field_update",
    "decide_case",
    "approve_capacity",
    "manage_staff",
    "propose_policy_change",
    "approve_policy_change",
    "manage_partners",
    "read_audit",
    "assist_citizen",
]

ROLES = {
    "warden": (
        "Wildlife warden",
        "Publishes park conditions and decides group permits and refunds",
    ),
    "immigration_officer": ("Immigration officer", "Decides flagged ETA cases"),
    "railways_supervisor": (
        "Railways supervisor",
        "Publishes timetable changes and approves capacity",
    ),
    "dept_admin": (
        "Department admin",
        "Manages staff in the department and proposes policy changes",
    ),
    "platform_admin": (
        "Platform admin",
        "Approves partners, manages all staff and approves policy",
    ),
    "auditor": ("Auditor", "Reads every audit and consent log; changes nothing"),
}

PERMISSIONS: list[tuple[str, str, str, str | None]] = [
    ("warden", "publish_field_update", "own_department", None),
    ("railways_supervisor", "publish_field_update", "own_department", None),
    ("warden", "decide_case", "own_department", "permits"),
    ("immigration_officer", "decide_case", "own_department", "eta"),
    ("railways_supervisor", "approve_capacity", "own_department", None),
    ("dept_admin", "manage_staff", "own_department", None),
    ("platform_admin", "manage_staff", "all", None),
    ("dept_admin", "propose_policy_change", "own_department", None),
    ("platform_admin", "propose_policy_change", "all", None),
    ("platform_admin", "approve_policy_change", "all", None),
    ("platform_admin", "manage_partners", "all", None),
    ("warden", "read_audit", "own_actions", None),
    ("immigration_officer", "read_audit", "own_actions", None),
    ("railways_supervisor", "read_audit", "own_actions", None),
    ("warden", "assist_citizen", "own_department", None),
    ("immigration_officer", "assist_citizen", "own_department", None),
    ("railways_supervisor", "assist_citizen", "own_department", None),
    ("dept_admin", "read_audit", "own_department", None),
    ("auditor", "read_audit", "all", None),
]


@dataclass(frozen=True)
class PolicyKey:
    label: str
    # "portal" values are read here and never pushed to an enforcer.
    target: Literal["gateway", "sovereign", "portal"]
    remote_key: str
    department: str
    unit: str
    default: float


POLICIES: dict[str, PolicyKey] = {
    "citizen_quota.wildlife": PolicyKey(
        "Yala permits kept for citizens",
        "gateway",
        "citizen_quota.wildlife",
        "wildlife",
        "ratio",
        0.3,
    ),
    "citizen_quota.railways": PolicyKey(
        "Train seats kept for citizens",
        "gateway",
        "citizen_quota.railways",
        "railways",
        "ratio",
        0.3,
    ),
    "quota.release_hours": PolicyKey(
        "Unused citizen share opens to partners",
        "gateway",
        "quota.release_hours",
        "platform",
        "hours before",
        48,
    ),
    "consent.lifetime_minutes": PolicyKey(
        "Consent lasts", "gateway", "consent.lifetime_minutes", "platform", "minutes", 30
    ),
    "partner.default_rate_limit": PolicyKey(
        "Default partner rate limit",
        "gateway",
        "partner.default_rate_limit",
        "platform",
        "per minute",
        60,
    ),
    "limits.train_bookings_per_traveller_per_day": PolicyKey(
        "Train bookings per person per day",
        "gateway",
        "limits.train_bookings_per_traveller_per_day",
        "railways",
        "bookings",
        2,
    ),
    "fee.wildlife.group_permit_request": PolicyKey(
        "Group permit fee", "gateway", "fee.wildlife.group_permit_request", "wildlife", "LKR", 200
    ),
    "fee.railways.book_seats": PolicyKey(
        "Train booking fee", "gateway", "fee.railways.book_seats", "railways", "LKR", 50
    ),
    "eta.R1_PASSPORT_VALIDITY.months": PolicyKey(
        "ETA rule R1: passport valid at least",
        "sovereign",
        "R1_PASSPORT_VALIDITY.months_after_arrival",
        "immigration",
        "months",
        6,
    ),
    "eta.R6_STAY_LENGTH.max_days": PolicyKey(
        "ETA rule R6: flag stays over",
        "sovereign",
        "R6_STAY_LENGTH.max_days",
        "immigration",
        "days",
        30,
    ),
    "retention.chat_days": PolicyKey(
        "Citizen chats kept after last use", "portal", "retention.chat_days", "platform", "days", 30
    ),
    "retention.closed_request_days": PolicyKey(
        "Closed citizen requests kept",
        "portal",
        "retention.closed_request_days",
        "platform",
        "days",
        90,
    ),
    "timers.reminder_days": PolicyKey(
        "Remind a citizen who has not answered after",
        "portal",
        "timers.reminder_days",
        "platform",
        "days",
        3,
    ),
    "timers.expiry_days": PolicyKey(
        "Close a request the citizen has not answered after",
        "portal",
        "timers.expiry_days",
        "platform",
        "days",
        7,
    ),
    "timers.escalation_working_days": PolicyKey(
        "Escalate a case waiting on an officer after",
        "portal",
        "timers.escalation_working_days",
        "platform",
        "working days",
        2,
    ),
    "retention.notification_days": PolicyKey(
        "Citizen emails and messages kept",
        "portal",
        "retention.notification_days",
        "platform",
        "days",
        90,
    ),
}

ETA_RULES = [
    ("R1_PASSPORT_VALIDITY", "Passport valid under 6 months after arrival"),
    ("R2_NAME_MISMATCH", "Name differs from an earlier visit"),
    ("R3_PRIOR_OVERSTAY", "Any earlier overstay"),
    ("R4_WATCHLIST", "On the watchlist (high priority)"),
    ("R5_ACCOMMODATION", "No accommodation for the first night (asks the partner)"),
    ("R6_STAY_LENGTH", "Stay over the day limit"),
]


PARK_OFFICES = {"yala": "off_yala"}


def park_office(target: str) -> str:
    return PARK_OFFICES[target.split("-")[0]]
