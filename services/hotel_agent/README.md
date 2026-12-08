# Hotel agent (`cg_hotel`, port 8100)

The demo partner, Cinnamon Life, outside government. It combines the trip concierge and Cinnamon's vehicle ride fleet in one service, using only what the gateway exposes.

## How it plans

1. `trip.py` reads the guest's message into a trip request (party size, dates, class, safari session, preferred block). It uses the partner model when `HOTEL_GOOGLE_API_KEY` is set and rules otherwise. Follow-up messages keep earlier choices.
2. `planner.py` reads live state through MCP (`wildlife.get_park_status`, `wildlife.search_slots`, `railways.search_trains`) and picks the train and block in code. It skips closed blocks and full or cancelled trains, and explains each change in one sentence.
3. It holds the room, then creates one consent request with the guest's on-behalf-of token, so only that guest can approve it.
4. After consent it books seats and the permit (MCP), schedules the Cinnamon fleet station transfer (`fleet.py`), and submits the ETA (A2A). It answers `proof_of_accommodation` from its own room records.
5. `ride.py`, `fleet.py`, and `watcher.py` power Cinnamon's vehicle fleet: guests can request standalone station drop-offs or safari transfers, and `watcher.py` follows the gateway's partner event stream (`GET /events`) to re-plan rides automatically when trains are delayed/cancelled or park blocks close.

## Routes

- Concierge: `POST /api/concierge/demo-login`, `POST /api/concierge/chat`, `POST /api/concierge/sessions/{id}/execute`, `GET /api/concierge/sessions/{id}/status`
- Fleet: `GET /api/fleet/rides`, `POST /api/fleet/rides`, `GET /api/fleet/rides/{id}`, `POST /api/fleet/rides/{id}/refresh`, `GET /api/fleet/feed`
- Partner / Health: `POST /webhooks/ceylongate` (verifies `X-CG-Signature`), `POST /a2a`, `GET /.well-known/agent-card.json`, `GET /healthz`

## Settings

Only `HOTEL_*` variables, read from `.env.hotel` (see `.env.hotel.example` in the repository root): auth mode, gateway and public URLs, the agent's own client credentials, the Cinnamon web app's client ID, Asgardeo base URL, model and API key, plus `HOTEL_WATCH_EVENTS` and `HOTEL_FLEET_PICKUP`.

The hotel agent is a stand-in for an outside company, so it shares no code or settings with the government services: it has its own config, errors, token checks and AI client, and talks to the platform only through the gateway's public MCP, A2A, events, and OAuth endpoints.

## Run alone

```bash
make dev-hotel-agent
```
