# Hotel agent (`cg_hotel`, port 8100)

The demo partner, Cinnamon Life, outside government. It combines the trip concierge and Cinnamon's vehicle ride fleet in one service, using only what the gateway exposes.

## How a trip is planned

Each chat message runs one turn of an ADK `Workflow` (`concierge_flow.py`):

```
brief_reader (LLM, JSON) -> read_brief (rules fill gaps) -> decide
  ask     -> ask_guest        one question with answer chips
  propose -> plan_trip        live CeylonGate checks + Cinnamon hotels and fleet -> concierge_writer -> check_reply
  hold    -> hold_rooms       room holds + one CeylonGate consent request
  book    -> start_booking    consent check, then a background booking job
  answer  -> concierge_writer -> check_reply
```

The model reads and writes; it never decides. Routing, holds, consent and bookings are graph edges and plain code. `check_reply` falls back to a plain draft when the model's text is empty, too long, leaks instructions or names a reference the facts don't contain. When the hosted model is busy or slow (`FallbackModel`, 20 s timeout), that call uses the rules and the model is skipped for a minute. Without `HOTEL_GOOGLE_API_KEY` the same graph runs on `RulesModel`.

1. **Questions.** The concierge asks for dates, party and interests (`trip.py`), one at a time with answer chips.
2. **Route.** `itinerary.py` builds the route across four Cinnamon hotels (Colombo, Kandy, Yala, Beruwala) from interests, pace and days.
3. **Live checks.** `planner.py` reads live state through MCP (`railways.search_trains`, `wildlife.get_park_status`, `wildlife.search_slots`, `wildlife.list_parks`). It picks trains and safari blocks in code and explains each change in one sentence. Legs past the 21-day sale horizon stay "later".
4. **Hold.** It holds rooms, then creates one consent request with its own agent token.
5. **Consent watcher.** It notices when the guest approves on CeylonGate and posts that in the chat.
6. **Booking.** Bookings run as a background job, so the chat stays open:
   - Hotels, then train seats and permits (MCP).
   - Then Cinnamon fleet rides.
   - Then the ETA over A2A. It answers `proof_of_accommodation` from its own room records.
   - Retrying is idempotent.

## Rides are planned, not booked weeks ahead

Trip rides are saved as `planned`. Every `HOTEL_DISPATCH_INTERVAL_SECONDS`, the fleet agent re-checks the train or park for rides whose pickup is within `HOTEL_DISPATCH_WINDOW_HOURS` (36 h). It then assigns a driver and posts the news in the trip's chat. A meet ride follows its train's arrival plus delay. `watcher.py` follows the gateway's event stream (`GET /events`) and re-plans rides when trains are delayed or cancelled or park blocks close.

## Answers that arrive later

An ETA can wait hours for an immigration officer. The gateway pushes a signed `task.updated` webhook to `POST /webhooks/ceylongate`. The agent then reads the task with its own agent token, verifies each signed outcome, and posts the decision in the chat. The guest's token isn't needed for that, so it works after the guest has left. Every `HOTEL_TASK_POLL_SECONDS`, a poll re-reads open tasks in case a webhook was lost. The web app polls `GET /api/concierge/sessions/{id}`, which makes no gateway calls, and shows updates as they land.

Trips, rides and room holds are kept in SQLite at `HOTEL_DATA_PATH`. A booking job interrupted by a restart is marked as interrupted; choosing Complete bookings finishes it without booking anything twice.

## Guest sign-in

Cinnamon keeps no guest accounts and never uses Asgardeo for guests. Testers get one username and password (`HOTEL_DEMO_USERNAME`, `HOTEL_DEMO_PASSWORD`); with either unset, sign-in is closed (503). `POST /api/concierge/demo-login` checks both in constant time and returns a session token the hotel signs itself, for the demo guest (`HOTEL_DEMO_GUEST_*`):

- HS256 with `HOTEL_SESSION_SECRET`, with issuer, audience (`HOTEL_WEB_CLIENT_ID`), `exp` (`HOTEL_SESSION_MINUTES`) and `jti`. Nothing is stored; rotating the secret signs everyone out.
- The token never leaves the hotel. The agent reaches CeylonGate with its own credentials, and every government item is approved by the traveller on CeylonGate. The gateway accepts the approved consent from the partner that requested it and acts for the citizen who approved.
- The web app keeps the token in `sessionStorage` (this tab only) and drops it at expiry or on a 401.

## Security

- Failed sign-ins are limited per address (5 per 15 minutes), on top of 10 sign-ins per minute.
- `security.py` rate-limits by IP and by guest (chat, book, read, ride, agent), caps body sizes, and sends strict security headers.
- Each trip and ride is checked against its owner, and ids are validated by pattern.
- Production refuses to start with local agent auth, the dev client secret, plain-http WSO2, wildcard CORS, a default or short session secret, or no tester username and password (8+ characters).

## Routes

- Concierge:
  - `POST /api/concierge/demo-login` and `POST /api/concierge/chat`.
  - `GET /api/concierge/sessions` and `GET /api/concierge/sessions/{id}`.
  - `POST /api/concierge/sessions/{id}/hold`, `POST .../execute`, `POST .../bookings/{reference}/refund` and `GET .../status`.
- Fleet: `GET /api/fleet/rides`, `POST /api/fleet/rides`, `GET /api/fleet/rides/{id}`, `POST /api/fleet/rides/{id}/refresh`, `GET /api/fleet/feed`.
- Partner and health: `POST /webhooks/ceylongate` (verifies `X-CG-Signature`), `POST /a2a`, `GET /.well-known/agent-card.json`, `GET /healthz`.

## Settings

The agent reads only `HOTEL_*` variables, from `.env.hotel`; see `.env.hotel.example` in the repository root. They cover:

- The agent's own sign-in to CeylonGate (`HOTEL_AUTH_PROVIDER`, client credentials, Asgardeo base URL), the gateway and public URLs.
- Guest sessions: `HOTEL_SESSION_SECRET`, `HOTEL_SESSION_MINUTES`, `HOTEL_DEMO_GUEST_EMAIL`, `HOTEL_DEMO_GUEST_NAME`, `HOTEL_DEMO_USERNAME`, `HOTEL_DEMO_PASSWORD`, `HOTEL_WEB_CLIENT_ID`.
- The model and its API key.
- `HOTEL_DATA_PATH`.
- Background agents: `HOTEL_BACKGROUND_AGENTS`, `HOTEL_DISPATCH_WINDOW_HOURS`, `HOTEL_TASK_POLL_SECONDS`, `HOTEL_CONSENT_POLL_SECONDS`.
- `HOTEL_WATCH_EVENTS` and `HOTEL_FLEET_PICKUP`.

The hotel agent stands in for an outside company, so it shares no code or settings with the government services. It has its own config, errors, token checks and AI client. It talks to the platform only through the gateway's public MCP, A2A, events and OAuth endpoints; `tests/hotel/test_partner_boundary.py` enforces this.

## Run alone

```bash
make dev-hotel-agent
```
