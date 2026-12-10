#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/ceylongate}"
cd "$APP_DIR"

APP_SERVICES=(sandboxes gateway sovereign-agent gov-portal-api hotel-agent)

compose() {
  docker compose -f docker-compose.prod.yml "$@"
}

python_in() {
  local service="$1" code="$2"
  compose run --rm --no-deps "$service" uv run --no-sync python -c "$code"
}

# Nothing may write while the data is replaced: workers would publish events for rows
# that are about to disappear.
compose stop "${APP_SERVICES[@]}"

for migrate_svc in sandboxes-migrate gateway-migrate sovereign-agent-migrate gov-portal-api-migrate; do
  compose run --rm "$migrate_svc"
done

# Rate limits, the public event feed, its sequence numbers and the stream consumer groups all
# refer to the old data. Each consumer recreates its group on its next read.
compose exec -T redis redis-cli FLUSHDB

python_in sandboxes "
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

python_in gateway "
import asyncio
from cg_common.cache import get_cache
from cg_gateway.db import get_database
from cg_gateway.seed import reset_and_seed

async def main():
    db = get_database()
    async with db.session() as session:
        await reset_and_seed(session)
    await db.dispose()
    await get_cache().aclose()

asyncio.run(main())
"

python_in gov-portal-api "
import asyncio
from cg_portal.db import get_database
from cg_portal.seed import reset_and_seed

async def main():
    db = get_database()
    async with db.session() as session:
        await reset_and_seed(session, demo_history=True)
    await db.dispose()

asyncio.run(main())
"

python_in sovereign-agent "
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

# Cinnamon keeps trips, rides and room bookings in SQLite on its volume. Left in place, they
# would point at bookings the gateway no longer has, and the fleet agent would try to confirm
# rides for them.
compose run --rm --no-deps --entrypoint python3 hotel-agent -c "
import glob, os
for path in glob.glob('/data/concierge.db*'):
    os.remove(path)
"

compose up -d --force-recreate "${APP_SERVICES[@]}"

wait_ready() {
  local name="$1" url="$2"
  for _ in $(seq 1 30); do
    if compose exec -T "$name" python3 -c "import urllib.request; urllib.request.urlopen('${url}', timeout=3)" >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
  done
  echo "${name} did not become ready after the reseed" >&2
  compose logs --tail 40 "$name" >&2
  return 1
}

for svc in sandboxes:8010 gateway:8000 sovereign-agent:8020 gov-portal-api:8030; do
  wait_ready "${svc%%:*}" "http://127.0.0.1:${svc##*:}/readyz"
done
wait_ready hotel-agent "http://127.0.0.1:8100/healthz"
compose restart caddy

echo "Demo data reset: government databases reseeded, Redis flushed, Cinnamon's trips cleared."
