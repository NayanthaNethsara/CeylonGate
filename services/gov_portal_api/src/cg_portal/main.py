import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from cg_common.cache import get_cache
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.jobs import start_jobs, stop_jobs
from cg_common.migrations import require_current
from cg_common.web import create_service_app
from fastapi import FastAPI

from cg_portal.db import get_database
from cg_portal.jobs import JOBS, consumers
from cg_portal.policies import push_values
from cg_portal.routers import (
    admin_partners,
    admin_policies,
    admin_staff,
    assist,
    auditor,
    citizen,
    command_box,
    events,
    home,
    me,
    officer_mcp,
    public,
    railways,
    supervisor,
    workbench,
)
from cg_portal.seed import is_seeded, reset_and_seed

logger = logging.getLogger(__name__)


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
    jobs = start_jobs(database, JOBS, consumers()) if get_settings().run_workers else []
    yield
    await stop_jobs(jobs)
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
    public,
    assist,
):
    app.include_router(module.router)
