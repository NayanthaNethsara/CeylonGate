from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.catalogue import PERMISSIONS, POLICIES, ROLES
from cg_portal.models import (
    Base,
    Department,
    ImpactCounter,
    Office,
    PolicyChange,
    PolicyValue,
    Role,
    RolePermission,
    Staff,
)

DEPARTMENTS = [
    ("wildlife", "Department of Wildlife Conservation"),
    ("immigration", "Department of Immigration and Emigration"),
    ("railways", "Sri Lanka Railways"),
    ("platform", "CeylonGate platform office"),
]

OFFICES = [
    ("off_yala", "wildlife", "Yala"),
    ("off_udawalawe", "wildlife", "Udawalawe"),
    ("off_wilpattu", "wildlife", "Wilpattu"),
    ("off_horton", "wildlife", "Horton Plains"),
    ("off_wildlife_hq", "wildlife", "Battaramulla"),
    ("off_imm_battaramulla", "immigration", "Battaramulla"),
    ("off_imm_kandy", "immigration", "Kandy"),
    ("off_rail_kandy", "railways", "Kandy"),
    ("off_platform", "platform", "Platform office"),
]

STAFF = [
    ("stf_perera", "K. Perera", "k.perera@wildlife.gov.lk", "wildlife", "off_yala", "warden", True),
    (
        "stf_jayasinghe",
        "R. Jayasinghe",
        "r.jayasinghe@immigration.gov.lk",
        "immigration",
        "off_imm_battaramulla",
        "immigration_officer",
        True,
    ),
    (
        "stf_wickramasinghe",
        "N. Wickramasinghe",
        "n.wickramasinghe@railway.gov.lk",
        "railways",
        "off_rail_kandy",
        "railways_supervisor",
        True,
    ),
    (
        "stf_silva",
        "D. Silva",
        "d.silva@ceylongate.gov.lk",
        "platform",
        "off_platform",
        "auditor",
        True,
    ),
    (
        "stf_rajapaksha",
        "A. Rajapaksha",
        "a.rajapaksha@ceylongate.gov.lk",
        "platform",
        "off_platform",
        "platform_admin",
        True,
    ),
    (
        "stf_fernando",
        "M. Fernando",
        "m.fernando@wildlife.gov.lk",
        "wildlife",
        "off_wildlife_hq",
        "dept_admin",
        True,
    ),
    (
        "stf_herath",
        "S. Herath",
        "s.herath@immigration.gov.lk",
        "immigration",
        "off_imm_battaramulla",
        "dept_admin",
        True,
    ),
    (
        "stf_kumar",
        "P. Kumar",
        "p.kumar@immigration.gov.lk",
        "immigration",
        "off_imm_kandy",
        "immigration_officer",
        False,
    ),
]


# Earlier demo activity for /impact, so the page has figures above the suppression threshold
# before the recording adds its own. Demo data only: never seed this into a pilot.
DEMO_HISTORY = {
    "task.completed.group_permit": 18,
    "task.completed.refund": 12,
    "task.completed.park_closure": 27,
    "task.completed.train_cancelled": 9,
    "pending.offered": 140,
    "pending.confirmed": 112,
    "session.lang.si": 96,
    "session.lang.ta": 41,
    "session.lang.en": 63,
    "reminded.sent": 22,
    "reminded.answered": 17,
}


async def reset_and_seed(
    session: AsyncSession, today: date | None = None, demo_history: bool = False
) -> None:
    for table in reversed(Base.metadata.sorted_tables):
        await session.execute(table.delete())
    start = today or date.today()
    now = datetime.now(UTC)
    session.add_all(Department(id=key, name=name) for key, name in DEPARTMENTS)
    session.add_all(Office(id=key, department_id=dept, name=name) for key, dept, name in OFFICES)
    session.add_all(
        Staff(
            id=staff_id,
            name=name,
            email=email,
            department_id=dept,
            office_id=office,
            role=role,
            mfa_enabled=active,
            status="active" if active else "invited",
            last_active_at=now if active else None,
        )
        for staff_id, name, email, dept, office, role, active in STAFF
    )
    session.add_all(
        Role(role=key, label=label, description=text) for key, (label, text) in ROLES.items()
    )
    session.add_all(
        RolePermission(role=role, permission=permission, scope_rule=rule, qualifier=qualifier)
        for role, permission, rule, qualifier in PERMISSIONS
    )
    session.add_all(
        PolicyValue(key=key, value={"v": policy.default}, effective_from=start - timedelta(days=60))
        for key, policy in POLICIES.items()
    )
    next_year = date(start.year + 1, 1, 1)
    session.add_all(
        [
            PolicyChange(
                id="pch_yala_quota",
                key="citizen_quota.wildlife",
                old_value={"v": 0.3},
                new_value={"v": 0.35},
                effective_from=next_year,
                reason="Citizen requests refused on 9 weekends in November",
                proposed_by="stf_fernando",
            ),
            PolicyChange(
                id="pch_stay_length",
                key="eta.R6_STAY_LENGTH.max_days",
                old_value={"v": 30},
                new_value={"v": 60},
                effective_from=start + timedelta(days=7),
                reason="About 40 fewer cases a week would reach officers",
                proposed_by="stf_herath",
            ),
        ]
    )
    if demo_history:
        session.add_all(ImpactCounter(key=key, count=count) for key, count in DEMO_HISTORY.items())
    await session.commit()


async def is_seeded(session: AsyncSession) -> bool:
    return (await session.scalar(select(Department.id).limit(1))) is not None
