# Ride agent (`cg_ride`, port 8200)

The demo Uber partner, outside government. It holds read-only scopes (`railways:read`, `wildlife:read`), touches no personal data and so never needs a guest's consent.

## How it plans

1. `ride.py` reads the rider's message into a ride request: station drop-off or safari transfer, train number, park, block, session, date, pickup place and riders. It uses Uber's model when `RIDE_GOOGLE_API_KEY` is set and rules otherwise.
2. `planner.py` reads live state through MCP:
   - Station drop-off: `railways.get_train_schedule` and `railways.search_trains`. Pickup = departure + delay - drive time - 20 minutes. A cancelled train moves the ride to the next running train on the route.
   - Safari transfer: `wildlife.get_park_status`. A closed block moves the drop-off to an open block; if every block is closed the ride is cancelled. Pickup = gate time - drive time - 15 minutes.
3. `watcher.py` follows the gateway's partner event stream (`GET /events`). Each `state.changed` that touches a ride's train (or run) or park on the ride's date re-plans that ride and records what changed.

## Routes

`POST /api/rides/demo-login`, `GET /api/rides` (the rider's rides, including ones a hotel booked for them), `GET /api/rides/feed` (government changes received, newest first), `GET /api/rides/access` (scopes and booking partners), `POST /api/rides`, `GET /api/rides/{id}`, `POST /api/rides/{id}/refresh` (re-check through MCP now), `POST /api/rides/{id}/try-booking` (asks CeylonGate to book with Uber's read-only access and records the `SCOPE_MISSING` refusal), `POST /api/partner/rides` and `GET /api/partner/rides/{id}` (business partners such as Cinnamon book transfers for their guests with an `X-Partner-Key` from `RIDE_PARTNER_KEYS`), `GET /.well-known/agent-card.json`, `GET /healthz` (includes whether the event stream is connected).

## Settings

Only `RIDE_*` variables, read from `.env.ride` (see `.env.ride.example` in the repository root). `RIDE_WATCH_EVENTS=false` turns the event watcher off (the tests do this). In local auth mode `RIDE_LOCAL_JWT_SECRET` must equal `LOCAL_JWT_SECRET`.

Like the hotel agent, it shares no code or settings with the government services.

## Run alone

```bash
make dev-ride-agent
```
