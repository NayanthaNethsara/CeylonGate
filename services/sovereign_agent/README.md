# Sovereign agent (`cg_sovereign`, port 8020)

A2A server for sensitive services: `eta_application` and `group_permit_request`. Reached only through the gateway (`/a2a` accepts only the gateway's `X-Internal-Token`; `/internal/*` accepts only the portal's, and officer decisions take the officer from the signed `X-Acting-Identity`). Outcomes are decided by the rules in `rules.yaml` (`policy.py`). The model only writes the officer's case brief (`briefs.py`). Approved ETAs carry a signed outcome (ES256 JWS). It never calls a ministry system itself: traveller records, ETA issue and group safari requests go through the gateway's sovereign-only routes, where they are audited.

## Routes

| Area | Routes |
|---|---|
| A2A | `POST /a2a` (JSON-RPC), agent card (served publicly by the gateway) |
| Health | `GET /healthz`, `GET /readyz` (PostgreSQL) |
| Internal | `GET /internal/cases`, `GET /internal/cases/{id}`, `POST /internal/cases/{id}/decision` (optional `travellers` for per-traveller decisions), `POST /internal/cases/{id}/request-info`, `GET /internal/stats`, `GET`/`PUT /internal/rules` (versioned snapshot from the portal; older versions are refused) |

Missing accommodation moves the task to `input-required` with a structured `proof_of_accommodation` request, which the partner agent answers on the same task.

## Settings

`DATABASE_URL`, `INTERNAL_TOKEN_{SOVEREIGN,PORTAL,GATEWAY}`, `PORTAL_IDENTITY_PUBLIC_KEY`, `GOV_SIGNING_KEY`, `GATEWAY_URL`, `PUBLIC_GATEWAY_URL`, `SOVEREIGN_MODEL_PROVIDER`, `SOVEREIGN_MODEL`, `SOVEREIGN_MODEL_URL`, `GOOGLE_API_KEY`. Without a model, cases still reach the officer with an empty brief and a timeline note; a background job adds the brief every minute once the model is back.

## Run alone

```bash
make dev-sovereign
```
