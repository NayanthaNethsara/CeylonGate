import logging

from cg_common.errors import CGError
from cg_common.jobs import Job
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.demand import scan
from cg_portal.policies import apply_due_changes, push_values

logger = logging.getLogger(__name__)
DEMAND_INTERVAL_SECONDS = 30
POLICY_INTERVAL_SECONDS = 60


async def scan_demand(session: AsyncSession) -> None:
    try:
        await scan(session)
    except CGError as error:
        logger.warning("demand job skipped: %s", error.message)


async def apply_policies(session: AsyncSession) -> None:
    """Apply approved changes that are due, then re-push every value so an enforcer that
    missed a push catches up within a minute."""
    try:
        await apply_due_changes(session)
        await push_values(session)
    except CGError as error:
        logger.warning("policies job skipped: %s", error.message)


JOBS = (
    Job("portal.demand", DEMAND_INTERVAL_SECONDS, scan_demand),
    Job("portal.policies", POLICY_INTERVAL_SECONDS, apply_policies),
)
