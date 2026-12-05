# Sandboxes (`cg_sandboxes`, port 8010)

Mock ministry systems for Railways, Wildlife, Immigration and the citizen registry. Internal only: every route and MCP server accepts only the gateway's or the sovereign agent's `X-Internal-Token`.

## Routes

| Router | Routes |
|---|---|
| Railways | Catalogue: `GET /railways/catalog`, `POST /railways/trains`, `GET`/`PATCH`/`DELETE /railways/trains/{train_no}`, `POST /railways/trains/{train_no}/status`. Runs: `GET /railways/trains` (search), `GET`/`PATCH /railways/runs/{run_id}`, `POST /railways/runs/generate`, `POST /railways/runs/{run_id}/carriages`. Bookings: `GET`/`POST /railways/bookings`, `GET`/`DELETE /railways/bookings/{pnr}`, `POST /railways/bookings/{pnr}/check-in`, `/rebook`, `GET /railways/bookings/affected`. `GET /railways/summary` |
| Wildlife | `GET /wildlife/parks/{park}/status`, `POST /wildlife/blocks/{block}/status`, `GET /wildlife/slots`, `POST /wildlife/permits`, `DELETE /wildlife/permits/{no}`, `GET /wildlife/permits/affected`, group requests, refunds |
| Immigration | `GET /immigration/travellers/{passport}`, `/history/{passport}`, `/watchlist/{passport}`, `POST /immigration/etas` |
| Citizens | `GET /citizens/{nic}`, alerts and acknowledgement, companions |
| Operations MCP | `/mcp/railways`, `/mcp/wildlife` (internal token). Not used by any service yet |
| Admin | `POST /admin/reset`, `GET /admin/quota`, `PUT /admin/quota` |

## Layout

`routers/` (HTTP), `schemas/` (request and response models), `services/` (railways and wildlife rules), `repositories/`, `mcp_servers/`, `common.py` (quota policy, Colombo time, references), `seed.py`.

## Behaviour

Closed blocks return `409 BLOCK_CLOSED`. Cancelled train runs return `409 RUN_CANCELLED`. Citizen quota ratios and the release window live in `sbx.quota_settings`, set by the gateway.

## Settings

`DATABASE_URL`, `INTERNAL_TOKEN_GATEWAY`, `INTERNAL_TOKEN_SOVEREIGN`.

## Run alone

```bash
make dev-sandboxes
```
