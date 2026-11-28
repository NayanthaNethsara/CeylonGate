# Hotel agent (`cg_hotel`, port 8100)

The demo partner, Cinnamon Life, outside government. It uses only what the gateway exposes.

## How it plans

1. `trip.py` reads the guest's message into a trip request (party size, dates, class, safari session, preferred block). It uses the partner model when `GOOGLE_API_KEY` is set and rules otherwise. Follow-up messages keep earlier choices.
2. `planner.py` reads live state through MCP (`wildlife.get_park_status`, `wildlife.search_slots`, `railways.search_trains`) and picks the train and block in code. It skips closed blocks and full or cancelled trains, and explains each change in one sentence.
3. It holds the room, then creates one consent request with the guest's on-behalf-of token, so only that guest can approve it.
4. After consent it books seats and the permit (MCP) and submits the ETA (A2A). It answers `proof_of_accommodation` from its own room records.

## Routes

`POST /api/concierge/demo-login`, `POST /api/concierge/chat`, `POST /api/concierge/sessions/{id}/execute`, `GET /api/concierge/sessions/{id}/status`, `POST /webhooks/ceylongate` (verifies `X-CG-Signature`), `POST /a2a`, `GET /.well-known/agent-card.json`.

## Settings

`GATEWAY_URL`, `PUBLIC_HOTEL_AGENT_URL`, `HOTEL_CLIENT_ID`, `HOTEL_CLIENT_SECRET`, `HOTEL_AGENT_ID`, `HOTEL_AGENT_SECRET`, `AUTH_PROVIDER`, `WSO2_*`, `PARTNER_MODEL`, `GOOGLE_API_KEY`.

## Run alone

```bash
make dev-hotel-agent
```
