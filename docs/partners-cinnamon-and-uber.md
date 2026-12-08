# Partners: Cinnamon Life (A2A) and Uber (MCP)

How a private company plugs into CeylonGate, what the two demo partners do, what is finished, and what is worth doing next for the hackathon. For the big picture read [hackathon-overview.md](hackathon-overview.md) first.

## 1. How any partner uses CeylonGate

Every partner follows the same path. Only the scopes it is granted differ.

| Step | What happens | Where in the code |
|---|---|---|
| 1. Apply and get approved | The company applies (`POST /partners/applications`). A platform admin approves selected scopes and a rate limit | `services/gateway/src/cg_gateway/routers/partner_portal.py`, portal `routers/admin_partners.py` |
| 2. Get an agent key | Partner-portal users create keys (sandbox or production, scopes, IP allowlist, expiry). Demo keys are seeded | `services/gateway/src/cg_gateway/seed.py` (`PARTNERS`, `DEV_SECRETS`) |
| 3. Agent token | The agent logs in with client credentials (Asgardeo, or `POST /local/oauth2/token` in dev) | `gateway_client.agent_token()` in both partner agents |
| 4. Read tools (MCP) | With the agent token alone: `railways.search_trains`, `railways.get_train_schedule`, `wildlife.get_park_status`, `wildlife.search_slots`, `wildlife.list_parks` | Gateway `mcp_server.py`, executors in `tools.py` |
| 5. Consent (bookings only) | Exchange the guest's token plus the agent token for an **OBO token**, then `POST /consents/requests` with items and travellers. The guest approves on the CeylonGate consent page. Passport numbers are sealed; the partner gets traveller tokens | Gateway `routers/consents.py`, `routers/local_oauth.py` |
| 6. Book (MCP) | `railways.book_seats`, `wildlife.book_permit` with the OBO token, `X-CG-Consent` and traveller tokens | Gateway `pipeline/` runs every check |
| 7. Sensitive tasks (A2A) | `SendMessage` to `POST /a2a/sovereign` (ETA application, group safari permit). The government agent may answer `input_required` and ask the partner a question | Gateway `routers/a2a_proxy.py`, `services/sovereign_agent` |
| 8. Stay in sync | Signed webhooks to the partner, and the SSE stream `GET /events` (`state.changed`, `service.paused`, own `booking.*`, `case.updated`) | Gateway `services/webhooks.py`, `routers/events.py` |

Every call in steps 4 to 7 goes through the pipeline in `services/gateway/src/cg_gateway/pipeline/`: authenticate, partner status, key, service switch, scope, idempotency, consent, rate limit, identity limit, citizen quota, execute, then audit, meter and publish.

**Partner rules that keep the demo honest:** a partner agent is a separate company. It has its own settings file (`.env.hotel`, `.env.ride`), its own error and auth code, and imports no government package. `tests/hotel/test_partner_boundary.py` and `tests/ride/test_ride_agent.py` fail if that changes.

## 2. Cinnamon Life (the A2A partner)

### What it shows

A hotel concierge that plans a whole trip and uses every part of the platform: MCP reads, consent, MCP bookings, A2A with the government agent, an A2A question answered by the hotel, signed outcomes and webhooks.

### What is done

It is further along than it looks. The full flow works end to end and is covered by `tests/hotel/` and steps of `make scenario`.

| File (`services/hotel_agent/src/cg_hotel/`) | Does |
|---|---|
| `trip.py` | Reads the guest's message into a trip (party, dates, class, safari session, preferred block). Gemini/Gemma if `HOTEL_GOOGLE_API_KEY` is set, a rules parser otherwise |
| `planner.py` | `plan_trip`: park status and slots, train search, picks the run and block in code and explains any change (closed block, full or cancelled train); holds the room; one consent request with the OBO token. `execute_approved_trip`: confirms the room, books seats and permit over MCP, submits ETAs over A2A, answers `proof_of_accommodation`, verifies the signed outcome JWS. `refresh_session_status`: consent status and A2A task status |
| `gateway_client.py` | Agent token (local, Asgardeo client credentials or Asgardeo agent identity), OBO exchange, MCP client, consent API, A2A `SendMessage` and `GetTask` |
| `a2a_server.py` | Cinnamon's own A2A endpoint and agent card. The government can ask it a structured question (proof of accommodation); requests must carry the government's detached signature |
| `webhook.py`, `signing.py` | Verifies `X-CG-Signature` on webhooks and updates task state; verifies outcome JWS against the gateway's JWKS |
| `rooms.py` | In-memory room holds and bookings |
| `apps/cinnamon-concierge` | Chat, itinerary, consent card with link, bookings and ETA status, live protocol trace, demo or Asgardeo sign-in |

### What is left (ranked by demo value)

| # | Item | Why it helps the demo | How |
|---|---|---|---|
| 1 | **React to live events** | Today Cinnamon only learns about closures when it re-plans. Showing "Block 1 just closed, your safari moved to Block 5" is the strongest live moment | Copy `cg_ride/watcher.py` and `gateway_client.stream_events` into the hotel agent. On `state.changed` for a booked block or train, call `wildlife.reschedule_permit` or `railways.rebook_booking` (both are MCP tools already) and add a line to the session |
| 2 | **Group safari permit over A2A** | Cinnamon already holds `wildlife:group.request` but never uses it. It shows the second A2A skill and the warden's counter-offer (`input_required`) | Add a branch in `planner.py` for groups above the jeep limit: `a2a_send({"skill": "group_permit_request", ...})`, then handle a counter-offer the same way `answer_government_request` handles `proof_of_accommodation`. Check the skill's exact payload in `services/sovereign_agent/src/cg_sovereign/a2a_bridge.py` |
| 3 | **Fixed route and party** | Only Kandy to Ella and Yala, and the guests are always the Müller family (`GUEST_PARTY`) | Read origin and destination in `trip.py`; take travellers from the signed-in guest's profile or a small form |
| 4 | **Sessions in memory** | A restart loses trips mid-demo | Fine for a hackathon. If needed, a JSON file or SQLite in the hotel agent, never the government database |
| 5 | ~~Book an Uber ride as part of the trip~~ **Done** | Shows two partners working together | After booking the train, `planner._book_uber_transfer` calls Uber's `POST /api/partner/rides` with `X-Partner-Key` (`cg_hotel/uber.py`). The government is not involved in that hop. The transfer appears under Bookings and refreshes with the trip |

Remember the demo starts with Cinnamon **pending**: a platform admin must approve it first (overview, step 1).

## 3. Uber (the MCP partner)

### What it shows

Least privilege and live data. Uber is approved for **read-only** scopes (`railways:read`, `wildlife:read`). It needs no consent and never sees personal data, but it still gets real value: pickups timed to the live train or park gate, moved automatically when the government announces a change. Any attempt to book is refused with `SCOPE_MISSING` and lands in the audit chain.

### How it works

| File (`services/ride_agent/src/cg_ride/`) | Does |
|---|---|
| `ride.py` | Reads "Drop me at Kandy station for train 1005 tomorrow from Cinnamon Citadel" or "Yala block 1 morning safari tomorrow from Tissamaharama" into a ride request. Model if `RIDE_GOOGLE_API_KEY` is set, rules otherwise |
| `planner.py` | **Station:** `railways.get_train_schedule` then `railways.search_trains`; pickup = departure + delay - drive time - 20 min; a cancelled train moves the ride to the next running train. **Safari:** `wildlife.get_park_status`; a closed block moves the drop-off to an open block; all closed cancels the ride; pickup = gate time - drive time - 15 min. `apply_event` re-plans rides touched by a `state.changed` event (train number, run ID or park block, on the ride's date) and records the change |
| `watcher.py` | Background task: follows `GET /events` on the gateway with the agent token, resumes with `Last-Event-ID`, reconnects every 5 seconds if dropped |
| `gateway_client.py` | Agent token, MCP client, SSE parser. Nothing else: no OBO, no consent, no A2A |
| `main.py` | `POST /api/rides`, `GET /api/rides/{id}`, `POST /api/rides/{id}/refresh`, `POST /api/rides/{id}/try-booking` (shows the `SCOPE_MISSING` refusal live), partner API `POST/GET /api/partner/rides` for hotels, demo login, agent card, health |
| `apps/uber-rides` | Sidebar app: Book a ride (two presets), My rides (history, including rides Cinnamon booked for the guest), ride detail (pickup, train or park facts, fare, changes, MCP trace, "Try to book" refusal test), Live feed (government events and the rides they re-planned), Access (scopes, what Uber can and cannot do, booking partners) |

Registration: `ptr_uber` with client `cl_uber_rides_01` / `uber-dev-secret`, seeded active in `services/gateway/src/cg_gateway/seed.py`. Partner-portal login: `mobility@uber.demo`.

### Demo

1. `make dev-ride-agent` and `make dev-uber`, then open `localhost:3002` and sign in.
2. Pick "Station drop-off" and request it. The trace shows `railways.get_train_schedule` and `railways.search_trains`; the card shows the pickup, platform and fare.
3. In CeylonGate as `n.wickramasinghe@railway.gov.lk`: Command Box, "Delay train 1005 by 40 minutes due to signal fault" for tomorrow (or Trains & capacity, Cancel the run, if there is no AI key).
4. The Uber card turns **rescheduled**, the trace shows a "Gov event" line, and Changes says what moved.
5. For safari: as `k.perera@wildlife.gov.lk` close Yala Block 1, then request the safari preset; the drop-off moves to an open block with the reason.
6. Press **Try to book a train seat** under "What Uber can see". CeylonGate refuses with `SCOPE_MISSING`, the trace shows a red Refused line, and the auditor sees the refused call in Oversight.
7. Cinnamon and Uber together: complete a Cinnamon trip; after the train is booked, Cinnamon books the Uber station transfer and shows it under Bookings.

### Ideas if there is time

- Show the effect of a service kill switch: an admin pauses railways and Uber's next check returns `SERVICE_PAUSED`.
- Uber could request a `railways:read` sandbox key from the partner portal to show the sandbox environment.

## 4. Tests

| Test | Covers |
|---|---|
| `tests/ride/test_ride_planning.py` | Parser, pickup arithmetic, delay event, events for other trains or days ignored, cancelled train, closed block, all blocks closed, ride ownership, SSE parsing. No database needed |
| `tests/ride/test_ride_agent.py` | No government code in the Uber package; Uber's token can search but booking is refused with `SCOPE_MISSING`; full HTTP flow against the in-process gateway: request a ride, an officer delays the train, the ride is rescheduled. Needs PostgreSQL and Redis (`make infra-up`) |
| `tests/hotel/` | Cinnamon's flow, signatures and partner boundary |
