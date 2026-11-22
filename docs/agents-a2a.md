# Sovereign Gov Agents, B2B Concierge & A2A Integration

Phase 2 implements the Google ADK agent layer across the isolated Sovereign Government (`services/agents-gov`, port `8001`) and External B2B (`services/agent-b2b`, port `8002`) zones, backed by PostgreSQL persistent sessions and the config-driven LLM factory in `packages/core`.

---

## 1. Config-Driven LLM Factory (`packages/core/src/ceylongate_core/llm_factory.py`)

`resolve_adk_model(zone, settings)` lets the sovereign government side swap from the Gemini API to a self-hosted OpenAI-compatible Gemma endpoint (e.g., Roar AI Colombo or Ollama) via `.env` without changing agent code:

- `GOV_LLM_PROVIDER=gemini` (default): returns `GOV_LLM_MODEL` (`gemini-2.5-flash`) directly to ADK.
- `GOV_LLM_PROVIDER=openai_compatible`: returns `LiteLlm(model=..., api_base=..., api_key=...)`.
- `litellm` is installed only in `services/agents-gov`, keeping `services/agent-b2b` lightweight on the Gemini API.

---

## 2. Sovereign Gov Zone (`services/agents-gov`, Port `8001`)

### Agents

| Agent | File | Protocol / Toolset | Purpose |
|---|---|---|---|
| `gov_immigration_agent` | `agents/immigration_a2a.py` | Exposed via `to_a2a()` at `/a2a/immigration`; calls `/mcp/internal/` (`check_eta_status`) | Answers ETA/visa eligibility queries over A2A without exposing citizen DB tables |
| `gov_officer_publisher_agent` | `agents/officer_agent.py` | Calls `/mcp/internal/` (`update_park_block_status`) | Converts plain-language officer updates into live park block state |
| `gov_citizen_assistant_agent` | `agents/citizen_agent.py` | Calls `/mcp/public/` (`search_train_schedules`, `issue_wildlife_permit`, MCP resources) | Free multilingual assistant (Sinhala, Tamil, English) with image document pre-check |

### Endpoints

- `GET /health`: returns `{"status": "ok", "service": "agents-gov"}`
- `GET /api/auth/whoami`: returns decoded `ActorContext`
- `GET /a2a/immigration/.well-known/agent-card.json`: public A2A discovery card
- `POST /a2a/immigration`: A2A JSON-RPC endpoint protected by `A2AAuthMiddleware` (requires valid WSO2 Bearer JWT)
- `POST /api/officer/publish`: requires `mcp:update_park_status` (`gov-mcp-internal` audience); forwards token to MCP Gateway
- `POST /api/citizen/assist`: requires valid WSO2 token; accepts optional `image_base64` + `image_mime_type`

---

## 3. External B2B Zone (`services/agent-b2b`, Port `8002`)

`cinnamon_life_concierge` (`concierge_agent.py`) enforces strict boundary isolation:

- Connects **only** to `gov-mcp-gateway` `/mcp/public/` via `McpToolset` (`use_mcp_resources=True`, tools `search_train_schedules`, `book_train_seat`, `issue_wildlife_permit`).
- Connects to `gov_immigration_agent` via ADK `RemoteA2aAgent` (`{AGENTS_GOV_URL}/a2a/immigration/.well-known/agent-card.json`).
- Never receives `postgres-gov` credentials or `/mcp/internal/` access.
- Exposes `POST /api/concierge/chat` forwarding the caller's Bearer token to both Public MCP and Remote A2A calls.

---

## 4. Persistent Postgres Sessions

Both `agents-gov` (`runner.py`) and `agent-b2b` (`concierge_agent.py`) use Google ADK's `DatabaseSessionService`:

- `agents-gov` persists sessions in `postgres-gov` (`DATABASE_URL` in Docker Compose / `GOV_DATABASE_URL` locally).
- `agent-b2b` persists sessions in `postgres-b2b` (`DATABASE_URL` in Docker Compose / `B2B_DATABASE_URL` locally).
- Redis and message brokers are intentionally omitted because all agent interactions are synchronous/streaming HTTP request-response flows.

---

## 5. Verification Commands

```bash
uv run pytest -v
uv run ruff check packages services tests
uv run ruff format --check packages services tests
```
