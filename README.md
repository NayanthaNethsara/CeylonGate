# CeylonGate

One safe front door to Sri Lanka's public services — making everyday government tasks effortless for citizens while opening new opportunities for local businesses to build on top of them. Demonstrated across three proof-of-concept ministries (Sri Lanka Railways, Department of Wildlife Conservation, and Immigration ETA), any government department can plug in behind one consent-enforced, auditable gateway:

- **For private businesses (Dual ROI):** Licensed partners integrate once through open **MCP** tools (instant deterministic bookings, like a vending machine) and **A2A** workflows (complex human-in-the-loop approvals, like an office clerk), paying metered LKR fees to build seamless hybrid services without ever seeing raw citizen NIC or passport numbers.
- **For citizens (`0 LKR` + `30%` quota reserve):** Citizens access the same gateway in **Sinhala, Tamil, English, and Singlish/Tanglish** via text or voice, with sealed one-tap confirmations, proactive disruption recovery, **Assist a Citizen** counter mode for non-digital users, and full PDPA privacy controls.
- **For officers, admins & auditors:** Multilingual ADK Field Updates workflow, Officer MCP tools, Immigration/Wildlife Workbench with structured AI briefs and mandatory override notes, two-person policy governance, SHA-256 hash-chained audit verification, and privacy-suppressed `/impact` metrics.
- **Open-source & sovereign by default (`AI_STACK=self_hosted`):** Designed to run entirely inside government infrastructure using open-weight **Gemma 4**, **ShieldGemma 9B**, **Faster-Whisper**, **eSpeak NG**, **vLLM**, and **ThunderID** (WSO2's open-source identity server) with zero cross-border data egress under Sri Lanka's **Personal Data Protection Act No. 9 of 2022 (PDPA)** (`AI_STACK=google` switches to Gemini API / Asgardeo; the hosted demo runs every agent on `gemini-3.5-flash-lite` because we have no GPUs for it yet).

## High-Level Architecture

```mermaid
flowchart LR
  subgraph edge["edge-net (Public)"]
    web["CeylonGate Web :3000"]
    cweb["Cinnamon Web :3001 (Demo Partner)"]
  end
  subgraph partner["partner-net (Zero Gov Secrets)"]
    hotel["Hotel Agent :8100 (cg_hotel - Concierge & Live Fleet)"]
  end
  subgraph gov["gov-net (Internal Government Network)"]
    gw["Gateway :8000 (MCP, A2A Proxy, 11-Step Pipeline, SSE)"]
    portal["Gov Portal API :8030 (ADK Citizen & Officer Agents, Assist, /impact)"]
    sov["Sovereign Agent :8020 (A2A Case Engine, YAML Rules, AI Briefs)"]
    sbx["Ministry Sandboxes :8010 (Railways, Wildlife, Immigration, Registry)"]
    pg[("PostgreSQL 16 (gw / sbx / sov / portal + Audit Chain)")]
    redis[("Redis 7 (Rate Limits, SSE, Streams)")]
    ai["Self-Hosted AI & IdP: vLLM (Gemma 4), ShieldGemma, Whisper, eSpeak NG, ThunderID"]
  end

  cweb --> hotel
  hotel -- "Public MCP + A2A + OBO Consent + SSE" --> gw
  web -- "Consent & Partner Portal" --> gw
  web -- "Citizen, Staff, Admin, Auditor" --> portal
  portal --> gw & sov
  gw --> sbx & sov
  gw & portal & sov & sbx --> pg
  gw & portal & sov --> redis
  portal & sov -. "AI_STACK=self_hosted (or Gemini API)" .-> ai
```

See [docs/diagrams.md](docs/diagrams.md) for the overview and 4 focused technical diagrams (MCP vs. A2A + fleet sequence, dual ADK workflows, closed-loop disruption fan-out, and scalable self-hosted deployment).

## Components

| Component | Port | Package / Path | Responsibility |
|---|---|---|---|
| Gateway | `8000` | `services/gateway` (`cg_gateway`) | Sole public partner surface: FastMCP tools, A2A proxy, consent & sealed traveller tokens, 11-step policy pipeline, LKR metering, SHA-256 audit chain, partner portal API, webhooks, SSE |
| Ministry sandboxes | `8010` | `services/sandboxes` (`cg_sandboxes`) | Internal stand-ins for Sri Lanka Railways, Wildlife Conservation, Immigration, and Citizen Registry |
| Sovereign agent | `8020` | `services/sovereign_agent` (`cg_sovereign`) | Internal A2A server (`a2a-sdk`) for ETA applications and group safari permits: YAML rules decide, AI drafts officer briefs, ES256 JWS signs outcomes |
| Gov portal API | `8030` | `services/gov_portal_api` (`cg_portal`) | Citizen/staff APIs, ADK `Workflow` citizen assistant (with `PiiVault`, STT, TTS, guardrails), ADK `Workflow` officer field updates, Assisted Counter Mode, timers/retention, `/impact`, Officer MCP bridge |
| Hotel agent (demo) | `8100` | `services/hotel_agent` (`cg_hotel`) | Isolated Cinnamon Life concierge and live-synced vehicle fleet (`GET /events` SSE) calling only public gateway endpoints with zero government secrets |
| CeylonGate web | `3000` | `apps/ceylongate` | React 19 + Vite app for citizens, `/citizen/privacy`, consent approval, staff workbench, `/staff/updates`, `/staff/assist`, admin, auditor, partner portal, and public `/impact` |
| Cinnamon web (demo) | `3001` | `apps/cinnamon-concierge` | React 19 + Vite hotel concierge and live vehicle-fleet portal with protocol trace |
| PostgreSQL 16 & Redis 7 | `5432`, `6379` | `docker-compose.yml` | Isolated schemas (`gw`, `sbx`, `sov`, `portal`), advisory locks, rate limits, SSE replay, and transactional outbox streams (`cg.cases`, `cg.tasks`, `cg.notify`, `cg.dead`) |
| Self-hosted AI & IdP | `8000-8003`, `8090` | `docker-compose.yml` (`--profile selfhost`) | `vLLM` (`gemma-4-31b-it`), `gemma-audio` (`gemma-4-e4b-it`), `faster-whisper-medium`, `shieldgemma-9b`, and `ThunderID` |

## Quickstart

Prerequisites: Python 3.12 with `uv`, Node 22 with `pnpm`, Docker.

```bash
cp .env.example .env              # government services; set GOOGLE_API_KEY for hosted demo AI
cp .env.hotel.example .env.hotel  # Cinnamon demo partner, kept separate on purpose
make sync                         # install Python workspace + web app dependencies
make infra-up                     # start PostgreSQL 16 and Redis 7
make seed                         # apply Alembic migrations, then load demo data into every schema
```

Run each service in its own terminal:

```bash
make dev-sandboxes   make dev-gateway   make dev-sovereign   make dev-portal
make dev-hotel-agent make dev-ceylongate make dev-cinnamon
```

Check `make health` to verify every service is ready. Alternatively, launch the containerized stack:

- **Demo / cloud AI stack (`AI_STACK=google` in `.env`):** `make up` (runs migrations and separates background workers into `*-worker` containers).
- **Sovereign self-hosted open-source stack (`AI_STACK=self_hosted`):** `docker compose --profile selfhost up -d --build` (see [docs/self-hosted.md](docs/self-hosted.md) for GPU sizing and data residency details).

See [docs/running.md](docs/running.md) and [docs/demo-users.md](docs/demo-users.md) for demo accounts, local auth vs. WSO2 Asgardeo/IS setup, and troubleshooting. Without `GOOGLE_API_KEY` or a local `vLLM` endpoint, rule-decided workflows continue safely without AI briefs or conversational drafting.

## Commands

| Command | What it does |
|---|---|
| `make migrate` | Apply every service's Alembic migrations |
| `make seed` | Apply migrations and reset every schema to seeded demo data |
| `make health` | Check `/readyz` across government services and `/healthz` on the hotel agent |
| `make test` | Run the full 294-test pytest suite against `ceylongate_test` and Redis db 1 |
| `make scenario` / `make demo-scenario` | Run the 17-step or Stage 9 end-to-end HTTP walkthrough against live services |
| `make evals` | Run the 80-case multilingual assistant evaluation suite (`en`, `si`, `ta`, `singlish`) |
| `make verify-audit` | Verify the SHA-256 audit hash chain integrity |
| `make lint` / `make format` | Run `ruff`, `oxlint`, and `prettier` checks/formatting |
| `make tokens` / `make internal-keys` | Print local dev tokens or generate service-to-service keys |
| `make up` / `make up-gov` / `make down` | Run or stop Docker Compose stacks |

## Repository Layout

```text
packages/cg_common/        shared library: auth, config, db, cache, errors, audit hashing, ES256 signing, Fernet sealing, outbox/streams, structured LLM calls, telemetry
services/<service>/src/    FastAPI services: routers -> services -> repositories -> models + migrations/
apps/<app>/src/            React 19 + Vite + TypeScript apps (views, components, lib)
evals/                     80-case multilingual evaluation suite (en, si, ta, singlish) and scoring harness
scripts/                   seed, end-to-end HTTP scenario, token, audit, and key utilities
tests/                     294 pytest tests covering all services, pipelines, ADK workflows, privacy, and end-to-end flows
deploy/                    Caddy reverse proxy config, AWS/host deploy, seed, and backup scripts
docs/                      architecture, diagrams, PDPA compliance, self-hosted guide, demo script, verification, evals
```

## Documentation

- [Technical diagrams](docs/diagrams.md): Overview diagram plus 4 focused Mermaid.js views and the open-source vs. cloud sovereignty matrix
- [Architecture](docs/architecture.md): components, trust boundaries, gateway pipeline, outbox streams, and main flows
- [PDPA compliance](docs/pdpa.md): alignment with Sri Lanka's Personal Data Protection Act No. 9 of 2022
- [Self-hosted deployment](docs/self-hosted.md): GPU sizing and data residency for `AI_STACK=self_hosted` (`vLLM`, Gemma 4, ShieldGemma, Whisper, eSpeak NG, ThunderID)
- [Running CeylonGate](docs/running.md) and [Demo users](docs/demo-users.md): local/Docker setup, seeded accounts, and Asgardeo configuration
- [Demo video script](docs/demo-script.md) and [Verifying by hand](docs/verification.md): 2:35 DevFest highlight walkthrough and role-by-role manual checklist
- [Multilingual evals](evals/README.md) and [Architecture review](docs/architecture-review.md): evaluation runner and engineering status
- Service READMEs: [gateway](services/gateway/README.md), [sandboxes](services/sandboxes/README.md), [sovereign agent](services/sovereign_agent/README.md), [gov portal API](services/gov_portal_api/README.md), [hotel agent](services/hotel_agent/README.md)
- [AGENT.md](AGENT.md): coding conventions for this repository
