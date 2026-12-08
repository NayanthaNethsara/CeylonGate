#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/ceylongate}"
cd "$APP_DIR"

compose() {
  docker compose -f docker-compose.prod.yml "$@"
}

for migrate_svc in sandboxes-migrate gateway-migrate sovereign-agent-migrate gov-portal-api-migrate; do
  compose run --rm "$migrate_svc"
done

compose run --rm --no-deps sandboxes \
  uv run --no-sync python -c "
import asyncio
from cg_sandboxes.db import get_database
from cg_sandboxes.seed import reset_and_seed

async def main():
    db = get_database()
    async with db.session() as session:
        await reset_and_seed(session)
    await db.dispose()

asyncio.run(main())
"

compose run --rm --no-deps gateway \
  uv run --no-sync python -c "
import asyncio
from cg_gateway.db import get_database
from cg_gateway.seed import reset_and_seed

async def main():
    db = get_database()
    async with db.session() as session:
        await reset_and_seed(session)
    await db.dispose()

asyncio.run(main())
"

compose run --rm --no-deps gov-portal-api \
  uv run --no-sync python -c "
import asyncio
from cg_portal.db import get_database
from cg_portal.seed import reset_and_seed

async def main():
    db = get_database()
    async with db.session() as session:
        await reset_and_seed(session)
    await db.dispose()

asyncio.run(main())
"

compose run --rm --no-deps sovereign-agent \
  uv run --no-sync python -c "
import asyncio
from cg_sovereign.db import get_database
from cg_sovereign.models import Base

async def main():
    db = get_database()
    async with db.engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())
    await db.dispose()

asyncio.run(main())
"

compose up -d --force-recreate sandboxes gateway sovereign-agent gov-portal-api hotel-agent

for svc in sandboxes:8010 gateway:8000 sovereign-agent:8020 gov-portal-api:8030; do
  name="${svc%%:*}"
  port="${svc##*:}"
  for attempt in $(seq 1 20); do
    if compose exec -T "$name" python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${port}/readyz', timeout=3)" >/dev/null 2>&1; then
      break
    fi
    sleep 2
  done
done

echo "Demo database seeded and services restarted cleanly."
