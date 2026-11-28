# Gateway (`cg_gateway`, port 8000)

The one front door. Every partner and citizen call runs through the policy pipeline (`pipeline/`): authenticate, partner status, agent key, service switch, scope, consent, rate limit, identity limits, quota, idempotency, execute, then audit, meter and publish. Refused calls are audited too.

## Routes

| Area | Routes |
|---|---|
| Partner agents | `/mcp` (7 MCP tools), `POST /a2a/sovereign` (A2A proxy), `GET /events` (SSE, `Last-Event-ID` replay) |
| Consent | `POST /consents/requests`, `GET /consents/requests/{id}`, `POST /consents/requests/{id}/approve`, `/deny` |
| Partner portal | `/partner/me`, `/usage`, `/billing`, `/tasks`, `/services`, `/activity`, `/credentials` (create, rotate, revoke), `/webhook` (read, update, test, deliveries) |
| Public | `POST /partners/applications`, `/.well-known/agent-card.json`, `/.well-known/jwks.json`, `/.well-known/oauth-protected-resource`, `/healthz` |
| Internal (`X-Internal-Token`) | `/internal/applications`, `/partners/{id}/revoke`, `/reinstate`, `/state-changes`, `/capacity`, `/citizen/tools/{tool}`, `/railways/runs`, `/wildlife/*`, `/audit`, `/audit/verify`, `/metrics`, `/consents`, `/bookings`, `/services/{id}/enable`, `/disable`, `/policies`, `/events`, `/a2a/updates` |
| Local auth only | `POST /local/oauth2/token` (client credentials and token exchange) |

Sandbox agent keys send `X-CG-Environment: sandbox`. Their bookings are simulated and never billed.

`/mcp` answers missing or invalid tokens with 401 and a `WWW-Authenticate` header that points to `/.well-known/oauth-protected-resource`. Partner calls need a live, registered agent key. People's routes (consent pages, partner portal) need a token issued to the government web app (decision D15).

## Settings

`DATABASE_URL`, `CACHE_URL`, `AUTH_PROVIDER`, `WSO2_*`, `INTERNAL_SERVICE_TOKEN`, `PII_HASH_KEY`, `GOV_SIGNING_KEY`, `SANDBOXES_URL`, `SOVEREIGN_AGENT_URL`, `PUBLIC_GATEWAY_URL`, `GOV_WEB_URL`, `HOTEL_AGENT_URL`. Fees, limits, quota ratios and consent lifetime come from policy values (`policy.py`, seeded from `fees.yaml`). Quota values are pushed to the sandboxes when they change.

## Run alone

```bash
make dev-gateway
```
