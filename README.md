# CeylonGate

Governed agentic digital public infrastructure for Sri Lanka. Government services (Sri Lanka Railways, Department of Wildlife Conservation, Immigration ETA) are exposed to approved private-sector AI agents and to citizens through one governed front door, with consent, quotas, metering and a tamper-evident audit trail.

The repository holds two things:

| Part | What it is | Code |
|---|---|---|
| **Government platform** (the product) | The gateway, ministry systems, sovereign government agent, the government portal API and the government web app used by citizens, officers, admins, auditors and partner companies. | `services/gateway`, `services/sandboxes`, `services/sovereign_agent`, `services/gov_portal_api`, `apps/ceylongate`, `packages/cg_common` |
| **Cinnamon demo** (a sample partner) | A hotel concierge (Cinnamon Life) that plans trips by calling the platform's public MCP tools and A2A agent with the guest's consent, exactly as a real partner would. | `services/hotel_agent`, `apps/cinnamon-concierge` |
| **Uber demo** (a read-only partner) | A ride agent that times station drop-offs and safari transfers from live train and park status over MCP, and moves pickups when the government announces a delay or closure. No personal data, no consent needed. | `services/ride_agent`, `apps/uber-rides` |

Both parts are still in development. See [docs/architecture-review.md](docs/architecture-review.md) for what is finished, known gaps and the recommended next steps.

## Components

| Component | Port | Package | Responsibility |
|---|---|---|---|
| Gateway | 8000 | `cg_gateway` | The only public entry for partners. MCP tools, A2A proxy, consent, policy pipeline, quotas, metering, audit chain, partner portal API, SSE events |
| Ministry sandboxes | 8010 | `cg_sandboxes` | Internal stand-ins for the ministry systems of record: Railways, Wildlife, Immigration, citizen registry |
| Sovereign agent | 8020 | `cg_sovereign` | A2A server for sensitive services (ETA applications, group safari permits). Rules decide, AI writes the officer brief, officers decide flagged cases |
| Gov portal API | 8030 | `cg_portal` | Back end for the government web app: officer tools, admin, auditor, multilingual citizen assistant |
| Hotel agent (demo) | 8100 | `cg_hotel` | Cinnamon Life partner agent |
| Ride agent (demo) | 8200 | `cg_ride` | Uber partner agent: read-only MCP tools and the partner event stream |
| CeylonGate web | 3000 | `apps/ceylongate` | React app for citizens, staff, admins, auditors, partner companies and consent approval |
| Cinnamon web (demo) | 3001 | `apps/cinnamon-concierge` | Hotel guest concierge with a live protocol trace |
| Uber web (demo) | 3002 | `apps/uber-rides` | Rider app with live pickup changes and a protocol trace |
| PostgreSQL 16, Redis 7 | 5432, 6379 | `docker-compose.yml` | One database, one schema per service (`gw`, `sbx`, `sov`, `portal`); Redis for rate limits, revocation flags for partner event streams, and the event bus |

Identity is WSO2 Asgardeo (OAuth 2.1 with PKCE, token exchange for on-behalf-of, agent identities). AI runs on Google Gemini or Gemma through `google-genai` and Google ADK, or any OpenAI-compatible endpoint (vLLM).

## Quickstart

The full guide, with demo accounts, Docker, Asgardeo and troubleshooting, is [docs/running.md](docs/running.md). To check every feature by hand, follow [docs/verification.md](docs/verification.md).

Prerequisites: Python 3.12 with `uv`, Node 22 with `pnpm`, Docker.

```bash
cp .env.example .env              # government services; set GOOGLE_API_KEY for the AI features
cp .env.hotel.example .env.hotel  # Cinnamon demo partner, kept separate on purpose
cp .env.ride.example .env.ride    # Uber demo partner, kept separate on purpose
make sync                   # Python workspace + web app dependencies
make infra-up               # PostgreSQL and Redis
make seed                   # apply migrations, then load demo data into every schema
```

Run each service in its own terminal:

```bash
make dev-sandboxes   make dev-gateway   make dev-sovereign   make dev-portal
make dev-hotel-agent make dev-ceylongate make dev-cinnamon
make dev-ride-agent  make dev-uber
```

Then `make health` should show every service ready. Or run everything in containers with `make up`; compose runs each service's migrations as a one-off job before the service starts.

Services never create or change tables themselves: they refuse to start until the database is at the latest migration. After pulling changes that add a migration, run `make migrate`.

`AUTH_PROVIDER=local` (the default) signs tokens locally so the demo runs without Asgardeo; the web apps then offer demo sign-in with the [demo accounts](docs/running.md#demo-accounts). Set `APP_ENV=production` in any real deployment: services then refuse to start with local auth or default secrets.

AI features need `GOOGLE_API_KEY` (or a vLLM URL). Without a model, rule-decided work carries on: cases are decided without a brief, the Command Box is unavailable (officers use the dashboard buttons), the citizen assistant says it is unavailable, and the hotel agent falls back to a rules parser.

## Commands

| Command | What it does |
|---|---|
| `make migrate` | Apply every service's database migrations |
| `make seed` | Apply migrations, then reset every schema to the demo data |
| `make health` | Readiness of every service (`/readyz`: database and Redis) |
| `make test` | Full pytest suite. Runs every service in-process against the `ceylongate_test` database and Redis db 1 |
| `make scenario` | 17-step end-to-end walkthrough over HTTP against running services (local sign-in, fresh seed) |
| `make lint` / `make format` | ruff, oxlint and prettier |
| `make verify-audit` | Verify the audit hash chain |
| `make tokens` | Print local dev tokens |
| `make up` / `make down` / `make logs s=gateway` | Docker Compose |

## Repository layout

```
packages/cg_common/        shared library: auth, config, db, cache, errors, audit hashing, signing, telemetry
services/<service>/src/    one FastAPI service per folder: routers -> services -> repositories -> models,
                           plus migrations/ (Alembic history for the service's schema)
apps/<app>/src/            React + Vite apps: views (pages), components, lib (api client, auth, queries)
scripts/                   seed, scenario, token and audit utilities
tests/                     pytest, grouped by service; tests/system.py wires all services in-process
.github/workflows/          CI: lint, migration check and tests; lint and build for both web apps
docs/                      architecture, review, run guide and manual verification guide
```

## Documentation

- [Hackathon overview](docs/hackathon-overview.md): the problem, the solution and the architecture in plain language
- [Partners: Cinnamon and Uber](docs/partners-cinnamon-and-uber.md): how a partner plugs in, what is done, and what is left
- [Architecture](docs/architecture.md): components, trust boundaries, data ownership and the main flows
- [Architecture review](docs/architecture-review.md): current state, known gaps and recommended improvements
- [Running CeylonGate](docs/running.md): set-up, demo accounts, Docker, Asgardeo and troubleshooting
- [Verifying by hand](docs/verification.md): a step-by-step check of every feature, role by role
- Service READMEs: [gateway](services/gateway/README.md), [sandboxes](services/sandboxes/README.md), [sovereign agent](services/sovereign_agent/README.md), [gov portal API](services/gov_portal_api/README.md), [hotel agent](services/hotel_agent/README.md), [ride agent](services/ride_agent/README.md)
- [AGENT.md](AGENT.md): coding conventions for this repository
