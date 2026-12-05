# Gateway (`cg_gateway`, port 8000)

The one front door. Every partner and citizen call runs through the policy pipeline (`pipeline/`): authenticate, partner status, agent key, service switch, scope, consent, rate limit, identity limits, quota, idempotency, execute, then audit, meter and publish. Refused calls are audited too.

## Routes

| Area | Routes |
|---|---|
| Partner agents | `/mcp` (7 MCP tools), `POST /a2a/sovereign` (A2A proxy), `GET /events` (SSE, `Last-Event-ID` replay; token in the `Authorization` header, live key required) |
| Consent | `POST /consents/requests`, `GET /consents/requests/{id}`, `POST /consents/requests/{id}/approve`, `/deny` |
| Partner portal | `/partner/me`, `/usage`, `/billing`, `/tasks`, `/services`, `/activity`, `/credentials` (create, rotate, revoke), `/webhook` (read, update, test, deliveries) |
| Public | `POST /partners/applications`, `/.well-known/agent-card.json`, `/.well-known/jwks.json`, `/.well-known/oauth-protected-resource`, `/healthz`, `/readyz` (PostgreSQL and Redis) |
| Internal, portal only (`X-Internal-Token`) | Partners: `/internal/applications`, `/partners/{id}/revoke`, `/reinstate`. Operations: `/state-changes`, `/capacity`, `/railways/*` (trains, runs, counter bookings), `/wildlife/refunds` (a citizen only for a permit they own), `/wildlife/refunds/{id}/decision`, `/services/{id}/enable`, `/disable`, `/policies` (versioned snapshot; older versions are refused). Citizens: `/citizen/tools/{tool}`, `/citizen/profile`, `/citizen/alerts`, `/citizen/companions`, `/citizen/a2a`, `/citizen/a2a/tasks`. Audit: `/audit`, `/audit/verify`, `/audit/trace/{id}`, `/audit/export`, `/metrics`, `/consents`, `/bookings`, `/events`. Writes take the officer or citizen from the signed `X-Acting-Identity` header |
| Internal, portal only, for an officer | `/internal/mcp` (officer MCP tools, see below) |
| Internal, portal and sovereign agent | `/internal/wildlife/slots`, `/internal/wildlife/parks/{park}/status` |
| Internal, sovereign agent only | `/internal/a2a/updates` (task updates), `/internal/immigration/travellers/{passport}`, `/internal/immigration/etas`, `/internal/wildlife/group-requests` and `/{id}/decision` |
| Local auth only | `POST /local/oauth2/token` (client credentials and token exchange) |

Sandbox agent keys send `X-CG-Environment: sandbox`. Their bookings are simulated and never billed.

`/mcp` answers missing or invalid tokens with 401 and a `WWW-Authenticate` header that points to `/.well-known/oauth-protected-resource`. Partner calls need a live, registered agent key. `/internal/mcp` holds the officer MCP tools (`officer_mcp.py`): railway runs, bookings, cancellations, delays and extra carriages; park status, slots, block closures and refund decisions. Only the portal may call it, with the officer's signed identity. A railway tool needs a railways officer and a wildlife tool a wildlife officer. Changes run through `services/operations.py`, the same code as the staff screens, so they are audited under the officer's name.

People's routes (consent pages, partner portal) need a token issued to the government web app, so a token from another app cannot be replayed here.

## Layout

`routers/` (public, `internal/` for government services, one module per area), `ministries/` (one adapter per ministry system; the only code that calls them), `pipeline/` (policy checks), `services/` (A2A routing, webhooks with retries, `record_action` for audit and events, `operations` for officer changes), `repositories/`, `tools.py` (MCP tool executors), `mcp_server.py` (partner tools), `officer_mcp.py` (officer tools), `audit_log.py` (hash chain), `periods.py` (today and this month in Colombo time, for dashboards and billing), `policy.py` and `fees.yaml`.

A background task retries failed partner webhooks every 15 seconds.

## Settings

`DATABASE_URL`, `CACHE_URL`, `AUTH_PROVIDER`, `WSO2_*`, `INTERNAL_TOKEN_{GATEWAY,PORTAL,SOVEREIGN}`, `PORTAL_IDENTITY_PUBLIC_KEY`, `PII_HASH_KEY`, `GOV_SIGNING_KEY`, `SANDBOXES_URL`, `SOVEREIGN_AGENT_URL`, `PUBLIC_GATEWAY_URL`, `GOV_WEB_URL`, `HOTEL_AGENT_URL`. Fees, limits, quota ratios and consent lifetime come from policy values (`policy.py`, seeded from `fees.yaml`). Quota values are pushed to the sandboxes when they change.

## Run alone

```bash
make dev-gateway
```
