# Gov portal API (`cg_portal`, port 8030)

Back end for the government web app: officers, administrators, auditors and citizens. Every staff route declares its permission (`access.py`), and role, department and office come from `portal.staff` (decision D3).

## Routes

| Area | Routes |
|---|---|
| Sign-in | `POST /auth/demo-login` (local auth only), `GET /me`, `GET /me/permissions`, `GET /events` (SSE) |
| My work | `GET /tasks`, `POST /tasks/{id}/done`, `GET /home/summary` |
| Command Box | `POST /command-box/interpret`, `POST /command-box/{id}/confirm`, `/cancel`, `GET /command-box/history`, `/park-status` (Yala blocks) |
| Workbench | `GET /workbench/cases`, `GET /workbench/cases/{id}`, `POST /workbench/cases/{id}/decision`, `/request-info`, `/stats`, refunds |
| Supervisor | `GET /supervisor/load`, `/suggestions`, `POST /supervisor/scan`, `/suggestions/{id}/approve`, `/decline` |
| Administration | `/admin/applications`, `/admin/partners`, `/admin/staff`, `/admin/roles`, `/admin/services`, `/admin/policies`, `/admin/policies/changes` (two-person approval) |
| Auditor | `/auditor/metrics`, `/audit`, `/verify`, `/consents`, `/overrides`, `/refusals`, `/records` |
| Citizen | `POST /citizen/turn`, `POST /citizen/sessions/{id}/pending/{booking}/confirm`, `/cancel`, `GET /citizen/bookings`, `/data-log`, `/consents`, cancel and withdraw |

Background jobs: the capacity scan runs every 30 seconds, and approved policy changes are applied at their effective date every 60 seconds.

## Settings

`DATABASE_URL`, `CACHE_URL`, `AUTH_PROVIDER`, `INTERNAL_SERVICE_TOKEN`, `GATEWAY_URL`, `SOVEREIGN_AGENT_URL`, `OFFICER_MODEL_*`, `CITIZEN_MODEL_*`, `GOOGLE_API_KEY`. Without a model, the Command Box and capacity text fall back to rules, and the citizen assistant says it is unavailable.

## Run alone

```bash
make dev-portal
```
