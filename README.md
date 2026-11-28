# CeylonGate

Governed Agentic Digital Public Infrastructure (DPI) for Sri Lanka, built for Google DevFest Sri Lanka 2026 (Track 1: Government Digitalisation).

CeylonGate lets private companies combine government services (Railways, Wildlife, Immigration ETA) with their own products inside a sovereign governance boundary using **WSO2 Asgardeo** (OAuth 2.1 + PKCE, Token Exchange, Agent Identities, MCP Resources), **FastMCP** (Streamable HTTP MCP Gateway), **A2A** (Sovereign Government Agent delegation), and **Google AI** (`google-genai` and Google ADK).

## Architecture

| Component | Port | Package / Path | Responsibility |
|---|---|---|---|
| MCP Gateway | `8000` | `services/gateway` (`cg_gateway`) | Auth & partner checks, consent enforcement, quota split, tamper-evident audit chain, LKR metering, MCP tools, A2A proxy, partner portal API |
| Ministry Sandboxes | `8010` | `services/sandboxes` (`cg_sandboxes`) | Internal-only Sri Lanka Railways, Yala Wildlife, Immigration ETA, and citizen registry stores |
| Sovereign Gov Agent | `8020` | `services/sovereign_agent` (`cg_sovereign`) | A2A server handling Immigration ETA applications and Wildlife group permit requests with deterministic policy engine and officer escalations |
| Gov Portal API | `8030` | `services/gov_portal_api` (`cg_portal`) | Officer Workbench, Command Box, Staff/Role Admin, Auditor Oversight, and Multilingual Citizen Assistant |
| Hotel Partner Agent | `8100` | `services/hotel_agent` (`cg_hotel`) | External partner concierge agent (`Cinnamon Life`) calling public MCP tools, requesting consent, exchanging guest OBO tokens, and routing A2A tasks |
| CeylonGate Web | `3000` | `apps/ceylongate` | React + Vite + shadcn UI for citizens (Sinhala, Tamil, English), officers, admins, auditors, partners, and consent approval |
| Cinnamon Concierge Web | `3001` | `apps/cinnamon-concierge` | Hotel guest concierge UI with protocol trace and consent handoff |
| Infra | `5432`, `6379` | `docker-compose.yml` | PostgreSQL 16 (`postgres-gov`) and Redis (`redis`) |

Shared libraries live in `packages/cg_common`.

## Quickstart

### 1. Prerequisites

- Python `3.12+` with `uv`
- Node `22+` with `pnpm`
- Docker Desktop
- `GOOGLE_API_KEY` (optional; deterministic fallback planning runs when unset)

### 2. Local Development (SQLite or Compose Infra)

```bash
cp .env.example .env
make sync
make seed
```

Start each service in a separate terminal:

```bash
make dev-sandboxes     # Port 8010
make dev-gateway       # Port 8000
make dev-sovereign     # Port 8020
make dev-portal        # Port 8030
make dev-hotel-agent   # Port 8100
make dev-ceylongate    # Port 3000
make dev-cinnamon      # Port 3001
```

Or run everything in Docker Compose:

```bash
make up
```

Then seed Postgres:

```bash
DATABASE_URL=postgresql+asyncpg://ceylongate:ceylongate_dev@localhost:5432/ceylongate uv run python -m scripts.seed --reset
```

Check health:

```bash
make health
```

## Verification & Scenarios

```bash
make lint       # ruff check/format, oxlint, prettier across web apps
make test       # pytest across gateway, sovereign, portal, hotel, sandboxes, common, scenario
make scenario   # end-to-end scripted walkthrough
make verify-audit
```

`make scenario` drives the five backend services over HTTP, including the hotel agent for planning, booking and the ETA flow, so start all of them first (or run `make up`). `make test` runs the same 17 steps in-process.

## Documentation

- [Concept and System Behaviour](docs/CeylonGate_Concept.md)
- [Implementation Guide](docs/CeylonGate_Implementation_Guide.md)
- [Architecture Decisions](docs/decisions.md)
- [Web Apps and Demo Walkthrough](docs/web-apps.md)
- [Migration Inventory](docs/migration/inventory.md)
- Service READMEs: [gateway](services/gateway/README.md), [sandboxes](services/sandboxes/README.md), [sovereign agent](services/sovereign_agent/README.md), [gov portal API](services/gov_portal_api/README.md), [hotel agent](services/hotel_agent/README.md)
