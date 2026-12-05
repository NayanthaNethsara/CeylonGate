# Gov portal API (`cg_portal`, port 8030)

Back end for the government web app: officers, administrators, auditors and citizens. Every staff route declares its permission (`access.py`). Role, department and office come from `portal.staff`, never from the token, so access changes take effect immediately.

## Routes

| Area | Routes |
|---|---|
| Health | `GET /healthz`, `GET /readyz` (PostgreSQL and Redis) |
| Sign-in | `POST /auth/demo-login` (local auth only), `GET /me`, `GET /me/permissions`, `GET /events` (SSE, filtered by role and department; see `event_access.py`) |
| My work | `GET /tasks`, `POST /tasks/{id}/done`, `GET /home/summary` |
| Command Box | `POST /command-box/interpret`, `POST /command-box/{id}/confirm`, `/cancel`, `GET /command-box/history`, `/park-status` (Yala blocks) |
| Workbench | `GET /workbench/cases`, `GET /workbench/cases/{id}`, `POST /workbench/cases/{id}/decision`, `/request-info`, `/stats`, refunds |
| Supervisor | `GET /supervisor/load`, `/suggestions`, `POST /supervisor/scan`, `/suggestions/{id}/approve`, `/decline` |
| Railways | `GET /railways/summary`, `/trains` (fleet with status), `POST /railways/trains`, `PATCH`/`DELETE /railways/trains/{no}`, `POST /railways/trains/{no}/status`, `/runs/generate`, `PATCH /railways/runs/{id}`, `POST /railways/runs/{id}/carriages`, `GET`/`POST /railways/bookings`, `POST /railways/bookings/{pnr}/check-in`, `/cancel` |
| Officer MCP | `POST /mcp/officer`: an officer's AI client connects with their staff sign-in. Needs the `publish_field_update` permission; the call is forwarded to the gateway's officer tools with the officer's signed identity |
| Administration | `/admin/applications`, `/admin/partners`, `/admin/staff`, `/admin/roles`, `/admin/services`, `/admin/policies`, `/admin/policies/changes` (two-person approval) |
| Auditor | `/auditor/metrics`, `/audit`, `/verify`, `/consents`, `/overrides`, `/refusals`, `/records` |
| Citizen | `POST /citizen/turn`, `POST /citizen/sessions/{id}/pending/{booking}/confirm`, `/cancel`, `GET /citizen/bookings`, `/data-log`, `/consents`, cancel and withdraw |

Background jobs: the capacity scan runs every 30 seconds, and approved policy changes are applied at their effective date every 60 seconds.

## Layout

`routers/` (one per area), `services/command_box.py`, `repositories/`, `access.py` (staff and citizen access), `catalogue.py` (roles, permissions, policy keys), `policies.py` (apply and push policy values), `demand.py` (capacity scan), `clock.py` (today's date, fixed by the tests), and `citizen_ai/` (assistant runtime, model selection, ADK agents, tools, guardrails, PII vault, memory, persistence, mock email).

## Settings

`DATABASE_URL`, `CACHE_URL`, `AUTH_PROVIDER`, `INTERNAL_TOKEN_PORTAL`, `INTERNAL_TOKEN_GATEWAY`, `PORTAL_IDENTITY_KEY` (signs who is acting on calls to the gateway and sovereign agent), `GATEWAY_URL`, `SOVEREIGN_AGENT_URL`, `OFFICER_MODEL_*`, `CITIZEN_MODEL_*`, `GOOGLE_API_KEY`. Without a model, capacity suggestions are still made and explained by a later scan; the Command Box and partner summaries return `SERVICE_UNAVAILABLE`, and the citizen assistant says it is unavailable. The manual park-operations page works without a model.

## Run alone

```bash
make dev-portal
```
