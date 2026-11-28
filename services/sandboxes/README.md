# Sandboxes (`cg_sandboxes`, port 8010)

Mock ministry systems for Railways, Wildlife, Immigration and the citizen registry. Internal only: every route needs `X-Internal-Token`, and only the gateway and the sovereign agent call it.

## Routes

| Router | Routes |
|---|---|
| Railways | `GET /railways/trains`, `GET /railways/runs/{run_id}`, `POST /railways/bookings`, `DELETE /railways/bookings/{pnr}`, `GET /railways/bookings/affected`, `POST /railways/runs/{run_id}/carriages`, `POST /railways/trains/{train_no}/status` |
| Wildlife | `GET /wildlife/parks/{park}/status`, `POST /wildlife/blocks/{block}/status`, `GET /wildlife/slots`, `POST /wildlife/permits`, `DELETE /wildlife/permits/{no}`, `GET /wildlife/permits/affected`, group requests, refunds |
| Immigration | `GET /immigration/travellers/{passport}`, `/history/{passport}`, `/watchlist/{passport}`, `POST /immigration/etas` |
| Citizens | `GET /citizens/{nic}` |
| Admin | `POST /admin/reset`, `GET /admin/quota`, `PUT /admin/quota` |

Closed blocks return `409 BLOCK_CLOSED`. Cancelled train runs return `409 RUN_CANCELLED`. Citizen quota ratios and the release window live in `sbx.quota_settings`, set by the gateway.

## Settings

`DATABASE_URL`, `INTERNAL_SERVICE_TOKEN`.

## Run alone

```bash
make dev-sandboxes
```
