# CeylonGate

Governed Agentic Digital Public Infrastructure (DPI) for Sri Lanka, built for Google DevFest Sri Lanka 2026 (Track 1: Government Digitalisation).

CeylonGate bridges siloed public services and private partner AI assistants behind a sovereign governance boundary using **WSO2 Asgardeo (OAuth 2.1 + PKCE)**, **FastMCP** (Streamable HTTP MCP Gateway), and **Google ADK** (Agents + A2A).

## Architecture Overview

| Service / App | Port | Zone | Purpose |
|---|---|---|---|
| `services/gov-mcp-gateway` | `8000` | Sovereign Gov | FastMCP `/mcp/public` and `/mcp/internal`, JWT/scope auth, anti-scalping limiter, LKR metering, PDPA audit API |
| `services/agents-gov` | `8001` | Sovereign Gov | Officer Publisher agent, Free Multilingual Citizen agent, and Sovereign Immigration A2A agent (`/a2a/immigration`) |
| `services/agent-b2b` | `8002` | External B2B | Cinnamon Life Concierge ADK agent (`McpToolset` to `/mcp/public/` + `RemoteA2aAgent` to `agents-gov`) |
| `apps/ceylongate` | `3000` | Sovereign Gov UI | Vite + shadcn app for citizens, officers, administration, partner portal and consent, with WSO2 app-native sign-in |
| `apps/cinnamon-concierge` | `3001` | External B2B UI | Vite + shadcn hotel concierge chat with a scoped consent dialog and WSO2-hosted sign-in |
| `postgres-gov` / `postgres-b2b` | `5432` / `5433` | Isolated DBs | Separate PostgreSQL 16 databases for sovereign ministry/audit state and B2B agent sessions |

## Quickstart (Local Development)

### 1. Prerequisites

- Python `3.12+` with `uv`
- Node `22+` with `pnpm`
- Docker Desktop (for PostgreSQL 16)
- Google Gemini API key (`GOOGLE_API_KEY`) and WSO2 Asgardeo tenant settings

### 2. Configure Environment & Dependencies

```bash
cp .env.example .env
# Populate GOOGLE_API_KEY and WSO2_* / NEXT_PUBLIC_WSO2_* in .env
make sync
make db-up
make seed
```

### 3. Start All 5 Services

Run each in a separate terminal:

```bash
make dev-gateway      # Port 8000
make dev-agents-gov   # Port 8001
make dev-agent-b2b    # Port 8002
make dev-ceylongate   # Port 3000
make dev-cinnamon     # Port 3001
```

Verify health:

```bash
make health
```

## Full-Stack Docker Compose

Build and run all 7 containers (`postgres-gov`, `postgres-b2b`, `gov-mcp-gateway`, `agents-gov`, `agent-b2b`, `ceylongate`, `cinnamon-concierge`):

```bash
docker compose up --build -d
```

See [docs/deployment.md](docs/deployment.md) for single-VPS hosting instructions with HTTPS and WSO2 Asgardeo redirect configuration.

## Swapping Government Agents to Self-Hosted Gemma

The sovereign government zone can switch from Gemini API to an OpenAI-compatible Gemma endpoint (e.g., hosted on Roar AI Colombo or Ollama) via `.env` without changing agent code:

```env
GOV_LLM_PROVIDER=openai_compatible
GOV_LLM_MODEL=openai/gemma-4-12b-it
GOV_LLM_API_BASE=https://api.roar-ai.example/v1
GOV_LLM_API_KEY=your_api_key
```

The external B2B agent (`B2B_LLM_PROVIDER=gemini`) continues using the Gemini API independently.

## Verification

```bash
make lint
make test
```

## Documentation

- [Architecture & Protocol Matrix](docs/architecture.md)
- [Authentication & WSO2 Setup](docs/auth.md)
- [Gov MCP Gateway & Database](docs/gov-mcp-gateway.md)
- [Sovereign Agents & A2A](docs/agents-a2a.md)
- [Web Apps & E2E Walkthrough](docs/web-apps.md)
- [Single-VPS Docker Deployment](docs/deployment.md)
- [3-Minute Demo Script](docs/demo-script.md)
