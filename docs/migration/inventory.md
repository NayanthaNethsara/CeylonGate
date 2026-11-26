# Migration inventory

Step 1 and 2 of section 0.1 of the implementation guide: what exists today, and where each piece goes.

## Existing code

| Path | What it does today |
|---|---|
| `packages/core` (`ceylongate_core`) | Settings (pydantic-settings), WSO2 JWKS token verification, `ActorContext` parsing (user, delegated agent via `act`, autonomous agent), model resolution for `gov` and `b2b` zones |
| `services/gov-mcp-gateway` | FastAPI + FastMCP. `/mcp/public` (Yala status, train search, train booking, permit issue) and `/mcp/internal` (park block update, ETA check). Ministry tables, bookings and audit in one database. Sliding-window rate limit, LKR 50 fee for B2B clients, plain audit table, `/api/parks/yala`, `/api/trains`, `/api/audit`, `/api/metrics`, `/api/records/bookings` |
| `services/agents-gov` | ADK agents: officer publisher and citizen assistant (call the internal MCP), immigration agent exposed over A2A. Postgres-backed ADK sessions |
| `services/agent-b2b` | Cinnamon Life concierge ADK agent: public MCP toolset plus `RemoteA2aAgent` to the immigration agent |
| `apps/ceylongate` | Government web app (Vite, shadcn). Wired to the endpoints above where they exist |
| `apps/cinnamon-concierge` | Hotel web app (Vite, shadcn) |
| `tests/` | 23 tests for auth, gateway and agents |

## Mapping to the target structure (section 3)

| Existing | Target | Decision |
|---|---|---|
| `packages/core` | `packages/cg_common` | Adapt. Keep JWKS verification and `act` parsing. Add `ids`, `cache`, `events`, `audit`, `telemetry`, `models`, local auth provider and the `Principal` object |
| Ministry tables and logic in `gov-mcp-gateway` | `services/sandboxes` | Replace with the `sbx` schema, runs and slots with citizen quota, closures, ETAs |
| MCP, auth, rate limit, audit in `gov-mcp-gateway` | `services/gateway` | Adapt into the 12-step pipeline, consent API, metering, hash-chained audit, SSE, partner routes |
| Immigration A2A agent in `agents-gov` | `services/sovereign_agent` | Replace with case store, deterministic policy engine, AI briefs, signed outcomes |
| Officer and citizen agents in `agents-gov` | `services/gov_portal_api` | Adapt into Command Box parsing and the citizen planner, plus staff, admin, auditor, policies and citizen endpoints |
| `services/agent-b2b` | `services/hotel_agent` | Adapt later (partner side), after the government side passes the scenario |
| Old `/api/*` read routes on the gateway | `gov_portal_api` routes | Replace once the web app uses the new API |

## Order of work

Government side first, in the guide's order: `cg_common` → sandboxes → gateway → MCP tools → sovereign agent → gov portal API → web wiring → scenario script. Old services keep running until their replacement passes its tests, then move to `archive/`.
