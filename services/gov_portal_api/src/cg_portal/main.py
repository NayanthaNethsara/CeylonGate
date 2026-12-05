import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from cg_common.cache import get_cache
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.migrations import require_current
from cg_common.web import create_service_app
from fastapi import FastAPI

from cg_portal.db import get_database
from cg_portal.demand import scan
from cg_portal.policies import apply_due_changes, push_values
from cg_portal.routers import (
    admin_partners,
    admin_policies,
    admin_staff,
    auditor,
    citizen,
    command_box,
    events,
    home,
    me,
    officer_mcp,
    railways,
    supervisor,
    workbench,
)
from cg_portal.seed import is_seeded, reset_and_seed

logger = logging.getLogger(__name__)
DEMAND_INTERVAL_SECONDS = 30
POLICY_INTERVAL_SECONDS = 60


async def _every(seconds: int, job: str) -> None:
    while True:
        await asyncio.sleep(seconds)
        try:
            async with get_database().session() as session:
                if job == "demand":
                    await scan(session)
                else:
                    await apply_due_changes(session)
                    await push_values(session)
        except CGError as error:
            logger.warning("%s job skipped: %s", job, error.message)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    database = get_database()
    cache = get_cache()
    await database.verify_connection()
    await cache.ping()
    await require_current(database, "cg_portal")
    async with database.session() as session:
        if get_settings().app_env == "development" and not await is_seeded(session):
            await reset_and_seed(session)
        try:
            await push_values(session)
        except CGError as error:
            logger.warning("policy values not pushed at start-up: %s", error.message)
    jobs = [
        asyncio.create_task(_every(DEMAND_INTERVAL_SECONDS, "demand")),
        asyncio.create_task(_every(POLICY_INTERVAL_SECONDS, "policies")),
    ]
    yield
    for job in jobs:
        job.cancel()
        with suppress(asyncio.CancelledError):
            await job
    await cache.aclose()
    await database.dispose()


app = create_service_app(
    "gov-portal-api",
    accepted_apps=lambda settings: tuple(
        app_id
        for app_id in (settings.wso2_ceylongate_client_id, settings.wso2_staff_client_id)
        if app_id
    ),
    lifespan=lifespan,
    ready={
        "database": lambda: get_database().verify_connection(),
        "cache": lambda: get_cache().ping(),
    },
)
for module in (
    me,
    home,
    admin_partners,
    admin_staff,
    admin_policies,
    command_box,
    workbench,
    supervisor,
    railways,
    auditor,
    citizen,
    events,
    officer_mcp,
):
    app.include_router(module.router)
app.include_router(citizen.internal_router)
