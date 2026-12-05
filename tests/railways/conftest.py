from collections.abc import AsyncIterator
from datetime import date, datetime, time

import pytest
from cg_common.config import get_settings
from httpx import ASGITransport, AsyncClient

from tests.pg_test_db import TEST_DATABASE_URL, ensure_test_database, reset_schemas
from tests.system import INTERNAL_HEADERS

TODAY = date(2026, 11, 26)


@pytest.fixture
async def railways_client(monkeypatch) -> AsyncIterator[AsyncClient]:
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    get_settings.cache_clear()
    await ensure_test_database()
    from cg_sandboxes import common as sandbox_common
    from cg_sandboxes import railways_ops as sandbox_railways_ops
    from cg_sandboxes.db import get_database
    from cg_sandboxes.main import app
    from cg_sandboxes.models import SCHEMA, Base
    from cg_sandboxes.routers import admin as sandbox_admin
    from cg_sandboxes.routers import wildlife as sandbox_wildlife
    from cg_sandboxes.seed import reset_and_seed

    fixed_now = datetime.combine(TODAY, time(9, 0), tzinfo=sandbox_common.COLOMBO)
    for mod in (sandbox_common, sandbox_railways_ops, sandbox_admin, sandbox_wildlife):
        monkeypatch.setattr(mod, "now_colombo", lambda: fixed_now)

    get_database.cache_clear()
    database = get_database()
    await reset_schemas(database, (SCHEMA,))
    await database.create_all(Base)
    async with database.session() as session:
        await reset_and_seed(session, today=TODAY)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://sbx", headers=INTERNAL_HEADERS
    ) as client:
        yield client
    await database.dispose()
    get_database.cache_clear()
    get_settings.cache_clear()
