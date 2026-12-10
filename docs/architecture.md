# CeylonGate architecture

This document describes how the system works today. See [diagrams.md](diagrams.md) for detailed Mermaid diagrams, [pdpa.md](pdpa.md) for PDPA controls, [self-hosted.md](self-hosted.md) for the open-source self-hosted stack, and [architecture-review.md](architecture-review.md) for gaps and recommended changes.

## 1. What the system does

CeylonGate lets three kinds of caller use government services, each through a governed path:

| Caller | How they reach government services | Example |
|---|---|---|
| **Partner agents** (private companies' AI agents) | Public MCP tools and an A2A endpoint on the gateway, with an agent key and, for anything personal, the guest's consent | A hotel agent books a train seat and a safari permit for a guest |
| **Citizens** | The government web app and its multilingual AI assistant, signed in with their NIC | A citizen books seats in Sinhala, or asks the warden for a group permit |
| **Government staff** | The government web app, signed in with an official account and MFA, limited by role, department and office | A warden closes a park block; an immigration officer decides a flagged ETA |

Every call that touches a government system passes through the gateway's policy pipeline or an audited internal route, and lands in one tamper-evident audit chain.

## At a glance: privacy, security, scalability and capabilities

The design in four parts. Each row names the code that delivers it; the numbers in brackets point to the section with the detail.

### Privacy

| Control | How | Where |
|---|---|---|
| Models never see identity numbers | `PiiVault` replaces NICs, passports and phone numbers with tokens (`SELF`, `<PII:NIC_1>`) before any model call; the vault is sealed in the session row | `cg_portal/citizen_ai/` (5.3) |
| Partners never see identity numbers | A consent request seals traveller documents (Fernet) and returns one opaque token per traveller; the gateway unseals them only to call the ministry or the sovereign agent | `cg_gateway/routers/consents.py`, `pipeline/checks.py` (5.1) |
| Records keyed by reference, not NIC | `user_ref` is an HMAC of the NIC under `PII_HASH_KEY`; bookings, audit rows and requests store the reference | `cg_common/ids.py` |
| Data kept only as long as needed | Chats 30 days after last use, closed requests and messages 90 days (all policy values); identity numbers scrubbed from stored messages | `portal.retention` job (5.3) |
| Citizen control | `/citizen/privacy`: data log, JSON export, consent withdrawal, erase chats and memory | [pdpa.md](pdpa.md) |
| Counter privacy walls | Assist a Citizen cannot change consents, export data or erase memory | `cg_portal/routers/assist.py` (5.10) |
| Published figures cannot identify anyone | `/impact` suppresses counts below 5 and cells that would reveal them | `cg_portal/impact.py` |
| No cross-border inference by default | `AI_STACK=self_hosted` is the code default: Gemma 4 and ShieldGemma on vLLM inside `gov-net` (pilot-ready: code paths and tests, no GPUs yet). We have no GPUs for the hosted demo, so it runs every agent on Gemini API (`gemini-3.5-flash-lite`) and sends it only tokenised prompts | [self-hosted.md](self-hosted.md) |

### Security

| Control | How | Where |
|---|---|---|
| One front door | The gateway is the only public partner surface and the only writer to ministry systems; portal and sovereign agent use typed gateway routes | `cg_gateway/ministries/` (3) |
| Every call checked | 11-step pipeline: token, partner status, live key (environment, IP allowlist), service switch, scope on token, partner and key, idempotency, consent, rate limit, identity limits, citizen quota | `cg_gateway/pipeline/` (4) |
| Consent cannot be stretched | Each item matches one action and target, is single use (row-locked until the call commits), and caps people and fee | `pipeline/checks.py` |
| No identity from the request body | Per-service internal tokens, and a 60-second ES256 acting identity signed by the portal; receivers hold only the public key | `cg_common/internal.py` (3) |
| Rules decide, AI advises | YAML rules decide ETA flags and recovery options; AI writes briefs and drafts; officers must give a reason to overrule it; outcomes are ES256 JWS | `cg_sovereign/rules.yaml` (5.2) |
| AI cannot act alone | ADK workflow edges are code, a verifier checks figures against service results, and every write waits for the citizen's or officer's Confirm; regex guardrails plus fail-closed ShieldGemma (or optional Model Armor) | `citizen_ai/`, `officer_ai/` (5.3, 5.4) |
| Policy needs two people | A different platform admin approves each change (database check); pushes are versioned snapshots, so an old push is refused | (5.6) |
| Tamper-evident record | SHA-256 hash-chained audit log, verify and signed export | `gw.audit_log` (5.8) |
| Partner isolation | The partner agent has its own settings file with no government secret, and in production shares no network with government services: it reaches the gateway and receives webhooks only through the public domains | `docker-compose.prod.yml`, `cg_hotel/config.py` |
| Partner URLs cannot reach inside | In production, webhook and agent card URLs must be https and resolve only to public addresses, checked when set and again before each delivery; webhooks are signed | `cg_gateway/services/partner_urls.py` |
| Edge | Caddy terminates TLS with HSTS, blocks `/internal`, `/local` and API docs, and is the only forwarder whose client address the APIs trust | `deploy/Caddyfile` |
| Safe defaults | `APP_ENV=production` refuses to start with local auth or default secrets; staff MFA is enforced through `amr` when `STAFF_MFA_REQUIRED=true` (off on the public demo so judges can sign in) | `cg_common/config.py` (9) |

### Scalability

| Property | How | Where |
|---|---|---|
| Any copy serves any request | APIs keep no request state in memory: each citizen turn rebuilds its ADK session from the database, and each process holds one Redis subscription for all event streams | (7) |
| Background work runs once | Every job takes a PostgreSQL advisory lock per tick, so it can run in many copies; `RUN_WORKERS=false` moves it to `*-worker` containers | `cg_common/jobs.py` (7) |
| Reliable service-to-service events | Transactional outbox, Redis Streams consumer groups, at-least-once delivery, `processed_events` dedupe, retries and `cg.dead` | `cg_common/outbox.py`, `streams.py` (5.9) |
| Safe retries and healing | `Idempotency-Key` on bookings, sandbox idempotency keys, and a reconciliation job that heals booking drift | `cg_gateway/services/reconciliation.py` |
| Fair share under load | Per-partner token buckets in Redis; the citizen reserve keeps 30% of every run and slot for citizens | (4, 5.5) |
| Data can be split | One PostgreSQL schema and one migration history per service (`gw`, `sbx`, `sov`, `portal`), so each can move to its own database | (8) |
| Observable | OpenTelemetry spans per pipeline step and one `trace_id` across audit rows, fees, bookings and webhooks | `cg_common/telemetry.py` |

Limits today: the single-host `docker-compose.prod.yml` runs one copy of each service with jobs inside the APIs, and the demo hotel agent keeps trips in SQLite and rate limits in memory, so it runs as one copy.

### Capabilities

| For | What they can do |
|---|---|
| Licensed businesses | MCP tools to search, book, cancel, rebook and request refunds for trains and safaris; A2A tasks for ETA applications and group permits; guest consent; live `GET /events`; signed webhooks; a partner portal for keys, webhooks, usage and billing |
| Citizens | Chat or speak in Sinhala, Tamil, English or Singlish; one-tap confirmation; disruption recovery choices; requests that wait on officers; read-aloud; privacy controls; all at 0 LKR |
| Counter staff | Assist a Citizen: a 30-minute session after an SMS code or an audited NIC check, with large text, voice and printed receipts |
| Officers | Field updates in a multilingual ADK chat that shows affected bookings before publishing; workbench with AI briefs; Officer MCP tools; capacity suggestions |
| Admins and auditors | Partner approval, two-person policy changes, oversight, audit verification and signed export, public `/impact` |
| Ministries | Plug in by writing one typed adapter in `cg_gateway/ministries/`; the sandboxes are replaced one to one |

## 2. Components and networks

```mermaid
flowchart LR
  subgraph edge["edge-net (public)"]
    caddy["Caddy :443 (production)"]
    web["CeylonGate web :3000"]
    cweb["Cinnamon web :3001 (demo)"]
  end
  subgraph partner["partner-net (no government service)"]
    hotel["Hotel agent :8100 (demo)"]
  end
  subgraph gov["gov-net (internal)"]
    gw["Gateway :8000"]
    portal["Gov portal API :8030"]
    sov["Sovereign agent :8020"]
    sbx["Ministry sandboxes :8010"]
    pg[("PostgreSQL\ngw / sbx / sov / portal")]
    redis[("Redis")]
  end
  idp["Asgardeo (hosted) or ThunderID (self-hosted)"]
  llm["Gemini / Gemma / vLLM"]

  cweb --> hotel
  hotel -- "MCP + A2A + consent API, via the public gateway domain" --> caddy
  caddy --> gw
  caddy --> portal
  web -- "consent, partner portal" --> gw
  web -- "staff, citizen, admin" --> portal
  portal -- "internal" --> gw
  portal -- "internal" --> sov
  gw -- "internal" --> sbx
  gw -- "A2A (internal)" --> sov
  sov -- "task updates" --> gw
  gw -- "citizen task updates" --> portal
  gw & portal & sov & sbx --> pg
  gw & portal --> redis
  web & cweb & hotel -.-> idp
  portal & sov & hotel -.-> llm
```

| Service | Exposed to | Owns | Talks to |
|---|---|---|---|
| Gateway (`cg_gateway`) | Partners (MCP, A2A, consent, partner portal), web app (consent, partner portal) | `gw` schema: partners, keys, consents, bookings index, meter events, audit chain, A2A routes, webhooks, service switches, gateway policy values | Sandboxes, sovereign agent, portal (citizen A2A callbacks), partner webhooks |
| Ministry sandboxes (`cg_sandboxes`) | Internal only | `sbx` schema: trains, runs, rail bookings, parks, blocks, slots, permits, group requests, refunds, immigration records, ETAs, citizen registry, quota settings | Nothing |
| Sovereign agent (`cg_sovereign`) | Internal only (gateway forwards A2A to it) | `sov` schema: cases, case events, pending queries, rule thresholds, A2A task store (`sov.tasks`) | Gateway (also for every ministry call), LLM |
| Gov portal API (`cg_portal`) | Web app | `portal` schema: departments, offices, staff, roles and permissions, field updates, capacity suggestions, policy values and changes, citizen sessions, messages, memory, pending actions, email outbox | Gateway, sovereign agent, LLM |
| Hotel agent (`cg_hotel`, demo) | Cinnamon web app | Trip sessions, rides and room holds (SQLite, or memory when `HOTEL_DATA_PATH` is empty) | Gateway only, through its public domain, and its own LLM. Shares no code, settings or network with government services |

`packages/cg_common` is shared by every government Python service (not the hotel agent): settings, token verification, error model, DB and cache wrappers, audit hashing, ES256 signing, sealing (Fernet) for PII at rest, quota arithmetic, structured LLM calls and telemetry.

## 3. Identity and trust

### Token kinds

`cg_common.auth.principal_from_claims` turns a verified JWT into a `Principal`:

| Kind | How it is recognised | Channel | Used for |
|---|---|---|---|
| `partner_agent` | `cg_partner_id` claim, or Asgardeo `aut` of `AGENT`/`APPLICATION` | partner | Read-only MCP tools, consent requests, and bookings and A2A tasks under a consent the guest approved |
| `obo` | `act.sub` claim (RFC 8693 token exchange: guest token + agent token) | partner | The same, when the partner's guest also signs in to CeylonGate; the consent must be that guest's |
| `user` | anything else | citizen | Citizens, staff and partner-portal users in the web app |

`AUTH_PROVIDER=wso2` verifies against the identity provider's JWKS (`WSO2_JWKS_URL`, `WSO2_ISSUER`): Asgardeo for the hosted demo, ThunderID when self-hosted ([self-hosted.md](self-hosted.md#identity-thunderid)). `AUTH_PROVIDER=local` verifies HS256 tokens signed with `LOCAL_JWT_SECRET`; the gateway then also offers `POST /local/oauth2/token` (client credentials and token exchange) and the portal offers demo sign-in. The hotel agent's guests never sign in to CeylonGate: Cinnamon signs its own demo sessions (`services/hotel_agent/README.md`).

### Binding rules

- **App binding.** Tokens carry the client they were issued to (`aud`, `azp`). The portal accepts only the government web app's client IDs, the hotel agent only Cinnamon's, and consent approval and the partner portal only the government web app's. This stops a token from one app being replayed against another.
- **Staff.** The portal maps the verified email to `portal.staff`, refuses suspended accounts, requires the staff client ID when configured, and requires an MFA method in `amr`/`acr` (from the access token or the `X-CG-Id-Token` ID token, which must match `sub`, app and `at_hash`).
- **Partner agents.** The gateway resolves the partner from the agent's client ID, then requires a live registered key (not revoked, not expired, right environment, allowed IP), an active partner, and the scope on all three of token, partner grant and key.
- **MCP resource.** `/mcp` answers 401 with `WWW-Authenticate` pointing to `/.well-known/oauth-protected-resource`, and rejects user tokens.
- **Internal calls.** Each government service sends its own token in `X-Internal-Token` (`INTERNAL_TOKEN_PORTAL`, `_GATEWAY`, `_SOVEREIGN`), and every internal route names the services that may call it (`cg_common.web.internal_only`). Other callers get 401 (unknown token) or 403 (known service, wrong route).

  | Receiver | Routes | Allowed callers |
  |---|---|---|
  | Gateway | `/internal/*` | portal |
  | Gateway | `/internal/mcp` (officer MCP tools) | portal, with a signed officer identity |
  | Gateway | `/internal/wildlife/slots`, `/internal/wildlife/parks/{park}/status` | portal, sovereign agent |
  | Gateway | `/internal/immigration/*`, `/internal/wildlife/group-requests/*` | sovereign agent |
  | Sovereign agent | `/internal/*` | portal |
  | Sovereign agent | `/a2a` | gateway |
  | Sandboxes | all routes | gateway |

- **Ministry systems.** Only the gateway calls them, through `cg_gateway/ministries/` (one module per ministry with typed functions). The portal reaches them through typed gateway routes, and the sovereign agent reads traveller records, issues ETAs and files group safari requests through sovereign-only gateway routes (`routers/internal/cases.py`). Every write is audited at the gateway (`services/actions.record_action`); writes the sovereign agent makes are recorded as `sovereign-agent`, with the case and the deciding officer in the details. Moving a ministry from its sandbox to its real API means replacing its adapter module.
- **Officer MCP.** An officer's AI client connects to the portal's `POST /mcp/officer` with their staff sign-in. The portal checks the operations permission (`publish_field_update`) and forwards the request to the gateway's `/internal/mcp` with the officer's signed identity. The gateway gives railway tools only to railways officers and wildlife tools only to wildlife officers, and runs changes through the same code as the staff screens (`services/operations.py`), so they are audited under the officer's name.
- **Acting identity.** When an officer or citizen acts, the portal adds `X-Acting-Identity`: an ES256 token signed with `PORTAL_IDENTITY_KEY`, valid for 60 seconds, holding the staff ID, role, department and office, or the citizen's NIC (`cg_common.internal.Actor`). The gateway and sovereign agent hold only `PORTAL_IDENTITY_PUBLIC_KEY`. Write routes take the actor from this token (`ActingOfficer`, `ActingCitizen`), never from the request body, so the audit chain records who the portal says signed in. Citizen routes act only for the signed citizen (`/internal/citizen/profile`, `/alerts`, `/tools/{tool}`, `/a2a`; consent withdrawal). In development the key pair is derived from `LOCAL_JWT_SECRET`, so no set-up is needed.

## 4. The gateway policy pipeline

Every MCP tool call, every partner A2A task and every citizen booking runs `cg_gateway.pipeline.run_pipeline`. The checks run in order and stop at the first refusal:

| Step | Refuses with | Rule |
|---|---|---|
| `authenticate` | `UNAUTHENTICATED`, `FORBIDDEN` | Valid token; partner tokens must map to a registered partner and carry the MCP resource audience |
| `partner_status` | `PARTNER_REVOKED`, `PARTNER_PENDING` | The partner's status in the database |
| `credential` | `KEY_REVOKED`, `KEY_EXPIRED`, `WRONG_ENVIRONMENT`, `IP_NOT_ALLOWED` | Live key, matching `X-CG-Environment`, IP allowlist; sandbox keys never run delegated tasks |
| `service_enabled` | `SERVICE_PAUSED` | Service switch in `gw.service_catalogue` (kill switch for partners and citizens) |
| `scope` | `SCOPE_MISSING` | Scope on token, partner and key |
| `idempotency` | (returns the stored result) | A retried booking with the same `Idempotency-Key` from the same partner gets the first result, before consent and limits are re-checked |
| `consent` | `CONSENT_REQUIRED`, `CONSENT_INVALID`, `CONSENT_EXCEEDED` | Consent ID in `X-CG-Consent` from the partner that requested it (with an OBO token, for the same guest), unexpired, item matches the action and target, single use (the consent row stays locked until the call commits, so parallel calls cannot both use one item), travellers covered, pax and fee within limits |
| `rate_limit` | `RATE_LIMITED` | Per-partner token bucket in Redis |
| `identity_limit` | `IDENTITY_LIMIT` | Per-traveller limits per run and per day across all channels |
| `quota` | `NO_PARTNER_AVAILABILITY`, `NO_AVAILABILITY`, `RUN_CANCELLED`, `BLOCK_CLOSED` | Citizen reserve: partners cannot take seats or slots held for citizens until the release window |
| `execute` | upstream errors | Calls the ministry system, or simulates for sandbox keys |

After a successful call the gateway marks the consent item used, stores the idempotency result, appends an `allowed` audit entry, records the fee (unless billed on completion), and publishes events. A refused call rolls back and appends a `refused:<CODE>` audit entry naming the step.

Citizens use the same pipeline through `POST /internal/citizen/tools/{tool}`: the portal authenticates the citizen and signs their identity, and the gateway builds a citizen principal from the signed NIC. Partner-only steps are skipped; quota and identity limits still apply, and citizen fees are zero.

## 5. Main flows

### 5.1 Partner booking with consent (MCP)

```mermaid
sequenceDiagram
  participant G as Guest
  participant H as Hotel agent
  participant GW as Gateway
  participant W as Gov web app
  participant S as Sandboxes
  H->>GW: railways.search_trains, wildlife.search_slots (agent token)
  H->>GW: POST /consents/requests (agent token, items, travellers)
  GW-->>H: consent_url + traveller tokens (documents sealed, never returned)
  G->>W: open consent_url, sign in, approve
  W->>GW: POST /consents/requests/{id}/approve
  H->>GW: railways.book_seats (agent token, X-CG-Consent, traveller tokens)
  GW->>GW: pipeline checks
  GW->>S: POST /railways/bookings (document numbers)
  GW-->>H: booking, fee_lkr, trace_id
```

Partners never see passport or NIC numbers after the consent request: the gateway seals them and hands back per-traveller tokens.

### 5.2 Delegated sensitive services (A2A)

Partners (or citizens, for group permits) send `SendMessage` to `POST /a2a/sovereign`. The gateway runs the pipeline, replaces any caller metadata with its own (partner, consent, unsealed traveller documents), forwards to the sovereign agent, and records an `A2ARoute`.

The sovereign agent opens a `Case` and moves it through a checked state machine (`state.py`):

```
submitted -> working -> input_required <-> working -> awaiting_officer -> completed | rejected
```

- **ETA application.** Rules in `rules.yaml` (passport validity, name mismatch, overstay, watchlist, stay length) run per traveller against the immigration records. Travellers with no flags are approved by policy. Missing accommodation moves the task to `input_required` with a `proof_of_accommodation` request the partner agent answers. Flagged travellers go to an officer with an AI-written brief (if the model is down the case still goes to the officer, with a timeline note, and the brief is added in the background once the model is back); the officer decides in the workbench (a note is required to disagree with the AI recommendation). Each traveller's outcome is a signed ES256 JWS verifiable with the gateway's `/.well-known/jwks.json`.
- **Group safari permit.** Always goes to the warden, with an AI brief. The warden approves, rejects or counter-offers a start time; a counter-offer goes back to the requester as `input_required`.

Every officer decision or question writes a `case.updated` event to the sovereign agent's outbox in the same transaction (stream `cg.cases`, see 5.9). The event names the officer, so the gateway audits it under their name (`case.decided` or `case.asked`, with the decision and whether it overrode the AI recommendation) and it appears in their own activity and the auditor's views; updates the agent makes on its own stay `a2a.task_updated` under the agent. The gateway's `gateway-cases` consumer syncs the route, bills on completion, and sends a signed webhook to the partner (with retries) or, for citizens, writes `task.updated` to `cg.tasks`, which the portal's `portal-tasks` consumer turns into a request update, a chat note and a queued message (see 5.3).

The other direction works the same way. When a case reaches an officer, the sovereign agent writes `case.needs_officer` to `cg.cases` in the same transaction: on submission, and when a partner or citizen answers an officer's question (the question records who asked). The portal's `portal-officers` consumer puts it in the inbox (`portal.staff_notifications`) of the officer who asked, or, for a new case (or when the officer who asked can no longer decide it), of every active officer who decides that kind of case; a group safari goes only to the wardens of the office that runs its park (the event carries the block). It records a mock email to them. A closure refund request waits on a warden too: the gateway writes `refund.requested` to `cg.tasks` with the request, and the portal puts it in the inbox of the wardens of the permit's park. The staff app shows the inbox under a bell (`GET /me/notifications`, `POST /me/notifications/read`); each item links to the screen where the work is done. So an officer who asked a question on Friday finds the answer waiting on Monday.

My work (`GET /tasks`) is read live from where the work lives, by the officer's permissions (`decide_case` and its qualifier, `approve_capacity`, `approve_policy_change`, `manage_partners`, `propose_policy_change`), not by role name. A decision (a case, refunds, a capacity suggestion, a policy approval, a partner application) leaves the list when it is decided and cannot be marked done; only reminders (a closure ending, a policy change sent back) can. The figures above the list (`GET /home/summary`) are chosen the same way: a warden sees new bookings today, closures and refunds for their park; a railways supervisor sees new bookings today, runs delayed or cancelled today and open carriage suggestions; an ETA officer sees cases waiting, decided by policy today and overdue; admins see partner applications and policy changes awaiting them.

### 5.3 Citizen assistant

`cg_portal.citizen_ai` runs one turn per request:

1. **Guardrails.** Pattern checks for prompt injection and abuse, optionally Google Model Armor.
2. **PII vault.** NICs, passports and phone numbers are replaced with tokens (`SELF`, `NIC_1`, ...) before anything reaches the model; the vault is sealed in the session row.
3. **Agents.** The turn runs on a stateless ADK `Workflow` graph (`cg_portal/citizen_ai/nodes/workflow.py`): `citizen_router -> railways/wildlife/account/trip/chat node -> response_verifier -> screen_output`. A short router prompt picks one specialist (`trip` has every tool, for a train and a safari together or a disruption; `chat` has none); a clean `other` gets a fixed reply with no model, and a garbled answer goes to `trip`. A short answer (four words or fewer, not a question) to the question the last reply asked goes straight back to the specialist that asked it, with no router call (`router.kept` in the trace). The verifier runs only when the reply prepared a card, used a tool or states a figure, and not for a single short question with no figure in it, and it sees what the services returned this turn, so it checks each fare, time and seat count against the data; it can send the reply back to the same specialist once. The last node removes internal names and personal numbers, replaces a reply that leaks instructions, and runs the safety service. The conversation, shared memory, open requests and a two-week calendar (so weekday names come from a table, not the model) reach each node through its instruction, rebuilt from the database every turn. Each reply in the app lists what it was read from and whether it was checked.
   The prompts give every node one voice (`citizen_ai/prompts/shared_rules.md`): a patient public servant who guides rather than executes. A reply asks for at most one missing detail, recommends one option when there are several with the reason, says what needs the citizen first, and ends with one easy next step. A disruption starts with an apology before the choices. The verifier accepts a clarifying question or a suggested next step, so guidance is not sent back as an unsupported claim. Specialists ask for independent look-ups in one step, and ADK runs those calls in parallel. Each turn logs how long every model node took, for finding the slow step.
4. **Confirm before acting.** Tools that change anything (bookings, cancellations, group requests, refunds, consent withdrawal) only create a sealed `CitizenPendingAction`. Nothing happens until the citizen presses Confirm, which claims the action under a row lock and executes it through the gateway.
5. **Memory.** Sessions keep a rolling summary and recent messages; per-citizen memory keeps preferred language, companions and recent trip facts.
6. **Requests that wait.** A group safari request or a closure refund waits on a warden, sometimes for days. Each one is a row in `portal.citizen_tasks` (`cg_portal/citizen_ai/requests.py`): its state, who it waits on (`officer`, `citizen` or `none` once closed), when it last changed, and whether the citizen has seen the change. The row is opened when the citizen sends the request, and updated from `cg.tasks` events: `task.updated` for group safaris, `refund.decided` from the gateway when a warden decides a refund. An officer's change is marked unread, written into the chat the request came from (or the citizen's latest chat) in the citizen's language, and sent as a message (9). The same state arriving twice changes nothing. Every turn, the open and recently closed requests are read fresh into the assistant's context, and the coordinator has `list_my_requests` and `check_request`; its prompt forbids guessing an outcome, so an undecided request is reported as still with the officer, since a given date. The citizen app lists them at `GET /citizen/requests` (`POST /citizen/requests/read` clears the unread mark).
7. **Work while the citizen is away.** When an officer's action needs the citizen, the portal prepares the next step in their chat as ready choices (`cg_portal/citizen_ai/background.py`): Accept and Decline for a warden's counter-offer; a move to an open block with room in the same park, day and session, and a refund, when a closure hits a safari permit; a cancellation with a full refund when a train is cancelled (and the chat says the assistant can look for another train). The gateway emits `booking.disrupted` on `cg.tasks` for each citizen booking a closure or cancellation hits, in the transaction of its audit entry, and `booking.restored` when it is lifted (see 5.4). A closure or cancellation becomes a request waiting on the citizen (`park_closure`, `train_cancelled`), with an SMS. Rules choose the options, not the model, so this works with the model down. Nothing changes until the citizen confirms one choice; then the other choices are withdrawn, and acting on the booking any other way (the bookings page, the assistant) settles the request too. If the citizen has no chat, one is opened for the update.
8. **Timers.** The `portal.timers` job (every 5 minutes, `cg_portal/timers.py`) reminds a citizen once, by email, SMS and chat note, when a request has waited on them for `timers.reminder_days` (3), and closes it as `expired` after `timers.expiry_days` (7), withdrawing its choices; it never answers for the citizen. A case that has waited on an officer for `timers.escalation_working_days` (2) working days goes into the inbox of the department's admins and back to its deciders as overdue, once. Working days come from the office calendar (`cg_portal/office_calendar.py`): Monday to Friday except public holidays, including Poya days and public-institution holidays. The 2026 list was taken from a third-party site and must be checked against the gazette, and each new year added before it starts.
9. **Messages.** Email and SMS go through the `cg.notify` stream (`cg_portal/citizen_ai/notifications/`). A caller asks for a message with `add_notification` in the transaction of the change it reports; the portal's relay publishes it and the `portal-notifier` consumer group hands it to one provider per channel. Every message is emailed; an SMS is added only when the citizen must act or a request is decided, cut to two Unicode segments (134 characters). Identity numbers are scrubbed before the message is stored. Only mock providers exist: they write to `portal.citizen_notifications`, the inbox the citizen app shows. A real provider implements the same `send` and should pass the message key as an idempotency key, since a message can be handed over again after a crash; the inbox is unique on event and channel. Sending never blocks a citizen's request, any number of portal workers share it, and a message that keeps failing moves to `cg.dead`.
10. **Retention.** A chat can be continued for `retention.chat_days` (30) after its last use. The `portal.retention` job (hourly) deletes chats past that, except one a request was sent from while the request is open or closed less than that long ago; closed requests after `retention.closed_request_days` (90); and citizen emails and SMS, and officer inbox items, after `retention.notification_days` (90). These are policy values (5.6) that are read by the portal and never pushed. `DELETE /citizen/memory` deletes every chat, the citizen's memory and their closed requests at once; open requests stay so an officer's reply still reaches them.

### 5.4 Officer field updates

Wardens and railways supervisors type what changed, in Sinhala, Tamil or English, in a full-height conversational workspace (`/staff/updates`). `cg_portal.officer_ai` runs the turn on a stateless ADK `Workflow` graph (`screen_input -> officer_router -> drafting/lookup/chat -> officer_verifier -> screen_output`), keeping conversation drafts grounded in live ministry state and enforcing routing and guardrails in code. The draft shows the number of partner and citizen bookings affected. On confirm the portal calls the gateway's `/internal/state-changes`, which updates the ministry system, audits it and publishes `state.changed` for partners and dashboards. Manual operations screens (`/staff/park`, `/staff/capacity`) and Officer MCP (`/mcp/officer`) perform the same changes without requiring AI. Closing a block or cancelling a run on those screens needs a public reason, and the form shows how many partner and citizen bookings the change reaches before the officer confirms (`GET /command-box/effect`, which checks the officer may change that park or train and asks the gateway's `/internal/state-changes/effect`).

When a change touches a booking, the gateway tells whoever holds it, whichever channel it came through, in the same transaction as the audit entry (`tell_holders` in `cg_gateway/services/operations.py`). A closure, cancellation, delay or new timetable (a train's departure or arrival time edited) is `booking.disrupted`; reopening a block or restoring a train is `booking.restored`. Reopening touches the permits in the closure it ends; restoring touches a range only if a run in it was cancelled or late, so holders are not told about nothing.

- **Citizen booking:** an event on `cg.tasks`. For a closure or cancellation the portal opens a request and prepares choices in the citizen's chat; when it is lifted before the citizen acts, the request closes as `lifted`, the choices are withdrawn and the citizen is told the booking stands (a citizen who already moved, cancelled or asked for a refund keeps what they chose). A delay or new timetable leaves the booking standing: a chat note and a message, with no request.
- **Partner booking:** a signed webhook to that partner, staged with the change and retried until delivered. `booking.disrupted` names the booking, the action, the reason (and the delay or the new times) and `next_steps` (`wildlife.reschedule_permit` and `wildlife.request_closure_refund`, or `railways.rebook_booking` and `railways.cancel_booking`); `booking.restored` has no next steps. The public `state.changed` feed only drives live dashboards.

Since holders are told by the change itself, the drafting agent never offers to contact them; its draft says how many will be told.

Officers cannot go around this. A run's status changes only through the state change (run edits take platform and seats only), a train is taken out of service only by retiring it (which refuses while anyone holds a future booking), and the railways bookings screen cancels only counter sales: a citizen's or partner's booking is theirs to cancel, and at a counter an officer does it through Assist a citizen.

Permit holders can then ask for a refund: citizens through the assistant's `request_closure_refund` or `POST /citizen/bookings/{id}/decline-alternative`, partners through the MCP tool `wildlife.request_closure_refund` (their own bookings only, no fee). The wildlife system accepts a refund only for an issued permit on a block that is closed on the permit's date; the warden approves it in the workbench. The decision goes back the same way: `refund.decided` on `cg.tasks` for a citizen, a signed `refund.decided` webhook for a partner.

A request sent at a counter (Assist a citizen) records the officer who helped (`assisted_by` in the request's detail). Each officer decision on it also lands in that officer's inbox, so they can answer when the citizen comes back; the citizen is told on their own channels. A booking made at a counter keeps the officer too (`gw.bookings.assisted_by`), so a later closure or cancellation that hits it, and its lifting, reach that officer's inbox as well.

### 5.5 Capacity and citizen quota

Every run and slot has a citizen reserve (`citizen_quota.*` ratio, default 30%). Partners cannot book into it until `quota.release_hours` before departure. The portal scans the next 14 days every 30 seconds for runs above 85% load and suggests an extra carriage with an AI explanation (the load figures decide; without a model the suggestion is still made and the explanation is added by a later scan); the supervisor approves, and the added seats are split by the same ratio.

### 5.6 Policy governance

Policy values (fees, limits, quota ratios, consent lifetime, ETA thresholds, citizen data retention) live in `portal.policy_values`. A department or platform admin proposes a change with a reason and an effective date; a different platform admin must approve it (enforced by a database check constraint). Approved changes apply on their effective date and are pushed to the gateway (`/internal/policies`), the sovereign agent (`/internal/rules`) and, through the gateway, the sandboxes (`/admin/quota`).

Only the portal may push policy. Each push is a snapshot (`cg_common.policy.PolicySnapshot`): the policy version, the approved change that produced it, and the values. The version is the sum of the per-key versions in `portal.policy_values`, so it rises by one with every applied change. Each enforcer stores the version it last applied (reserved key `_snapshot`) and applies a newer snapshot, ignores the same one and refuses an older one with `CONFLICT`, so a stale or replayed push cannot roll policy back. The gateway records `policy.applied` in the audit chain, and commits only after the sandboxes accept any quota change. The portal pushes at start-up and on every run of its 60-second policy job, so an enforcer that missed a push catches up within a minute.

### 5.7 Partner lifecycle

Companies apply at `POST /partners/applications`; the officer model summarises the application for the platform admin, who approves selected scopes and a rate limit. Partner-portal users (owner, developer, finance) manage agent keys (sandbox or production, scopes, IP allowlist, expiry, rotation with a 24-hour overlap, revocation), webhooks and billing. A webhook must be on the host registered for the partner's agent card; in production both must be https and resolve only to public addresses, checked when they are set and again before every delivery (`services/partner_urls.py`). Revoking a partner marks it revoked, ends all its active consents and refuses the next call; a Redis flag also ends its open event streams (the seed resets these flags).

### 5.8 Audit and events

`gw.audit_log` is an append-only hash chain: each row's hash covers the previous hash and the row's fields. Appends are serialised with a PostgreSQL advisory lock. `/internal/audit/verify` recomputes the chain; `/internal/audit/export` returns a bundle with a detached ES256 signature. Auditors can follow one trace ID across audit rows, fees, bookings and webhooks. Each officer sees their own rows in My activity (`/staff/activity`), with look-ups made while helping a citizen hidden unless asked for. Dashboard and billing periods (today, this week, this month) start at midnight Colombo time (`cg_gateway/periods.py`).

Events (`booking.created`, `state.changed`, `consent.granted`, `case.updated`, ...) are published to a Redis channel with a replay buffer. Both streams are SSE with `Last-Event-ID` replay.

- **Partners** read `GET /events` on the gateway. The token must be in the `Authorization` header (never the URL, which ends up in logs), and the same checks as MCP apply: an approved partner and a live agent key. A partner sees public operational events (`state.changed`, `service.paused`, `service.resumed`) and events carrying its own `partner_id`; the stream ends if the partner is revoked.
- **Staff** read `GET /events` on the portal (browsers cannot set headers on `EventSource`, so the token is a query parameter). Each event type has a visibility rule in `cg_portal/event_access.py`: bookings go to their own ministry, cases to the officers who decide that kind of case, capacity suggestions to railways supervisors, partner, credential and traffic events to platform admins, policy events to those who propose or approve policy, and staff events to staff managers. Auditors with platform-wide audit access see everything except staff management. An event type without a rule is hidden from everyone; a test fails if a published event has no rule.

### 5.9 Service-to-service events (outbox and Redis Streams)

Updates that must reach another service, even when it is down, go through a transactional outbox and Redis Streams; the Redis channel in 5.8 only feeds live dashboards.

1. A service records the event with `cg_common.outbox.add_event` in the same transaction as the change, in its own `outbox` table (`sov.outbox`, `gw.outbox`, `portal.outbox`). The event exists if and only if the change commits.
2. The service's relay job (`<service>.outbox`, every second, one copy per tick) publishes unpublished rows with `XADD` and marks them published. Streams keep about 10,000 entries; the outbox is the record.
3. Consumers (`cg_common.streams.Consumer`) read through a consumer group, so every copy of a service shares the work. An event is acknowledged after its handler commits. Events a crashed copy held are claimed again after 60 seconds; an event that fails 5 times moves to `cg.dead`. Each handled event is recorded in the consumer's `processed_events` table, so a repeat is skipped.

| Stream | Producer | Event | Consumer group | Does |
|---|---|---|---|---|
| `cg.cases` | sovereign agent | `case.updated` | `gateway-cases` | sync the A2A route, bill, partner webhook or `task.updated` for a citizen, audit |
| `cg.cases` | sovereign agent | `case.needs_officer` | `portal-officers` | officer inbox item and mock email |
| `cg.tasks` | gateway | `task.updated`, `refund.decided`, `booking.disrupted`, `booking.restored` | `portal-tasks` | update, open or lift the citizen's request, prepare or withdraw choices, chat note, queue a message |
| `cg.tasks` | gateway | `refund.requested` | `portal-tasks` | inbox item for the wardens of the permit's park |
| `cg.notify` | portal | `notification.requested` | `portal-notifier` | send the email, and the SMS if asked |

Delivery is at least once. Handlers that commit more than once (the audit append commits) can repeat their earlier writes if a copy crashes mid-event; route sync is idempotent, and the citizen event commits together with the audit row. Tests run the relays and consumers with `Gateway.deliver_events()` in `tests/system.py`.

### 5.10 Assisted counter mode, public impact & Cinnamon fleet

- **Assisted counter mode (`/staff/assist`):** Staff with `assist_citizen` open a 30-minute session after an SMS one-time code or an audited in-person NIC check (`cg_portal/routers/assist.py`). The workspace offers large text, multilingual voice input, read-aloud TTS, and printable receipts while explicitly blocking staff from changing citizen consents, exporting data, or deleting memory (`FORBIDDEN`).
- **Public impact (`/impact`):** `cg_portal/impact.py` aggregates completed online requests and computes estimated office trips avoided, median time-to-decision, one-tap confirmation rate, Sinhala/Tamil chat share, and reminder response rate. Counts below `5` (and secondary cells that could reveal them by subtraction) are suppressed.
- **Cinnamon concierge (`cg_hotel/concierge_flow.py`, `planner.py`):** The guest chat is an ADK `Workflow` graph: `brief_reader -> decide -> plan/hold/book -> writer -> check_reply`. The model only reads the guest's words into a brief and writes the reply; code decides the next step, and holds and bookings run through the gateway's MCP tools. The planner opens one MCP session per turn and shares it across tools, and runs its independent live checks (trains, park status, safari slots, parks) together and once before it builds the plan. When the guest taps a suggested answer while the trip is still being gathered, the reader model is skipped. The host voice is in `cg_hotel/prompts/concierge.md`: a warm Sri Lankan host who acknowledges what the guest said, asks one question at a time, suggests but never pushes, and keeps replies to two to five sentences. The model is `HOTEL_MODEL` (`gemma-4-31b-it` by default; the hosted demo uses `gemini-3.5-flash-lite`).
- **Cinnamon fleet (`cg_hotel/fleet.py`, `watcher.py`):** When Cinnamon Life books a guest's train seats or safari permit, it automatically schedules a matching vehicle-fleet transfer and watches the gateway's `GET /events` SSE stream to re-plan pickups if a train is delayed/cancelled or a park block closes.

## 6. Errors

Every service returns errors as `{"error": {"code", "message", "trace_id"}}`. Codes and HTTP statuses are defined once in `cg_common.errors`. Internal calls re-raise the upstream code, so a refusal deep in the sandboxes reaches the caller unchanged. MCP tools return the same body inside a `ToolError`; A2A returns it in the JSON-RPC `error.data`.

## 7. Code layout

Each Python service follows the same layers:

```
main.py           app factory, lifespan (connect, check the schema is at the latest migration,
                  seed an empty dev database, background jobs when RUN_WORKERS), readiness checks
jobs.py           the service's background jobs (gateway, portal, sovereign agent)
worker.py         runs those jobs in a process of its own: python -m <package>.worker
migrations/       Alembic history for the service's schema (version table lives in that schema)
routers/          HTTP routes: validation, access checks, response models
services/         business logic shared by routes and background jobs
repositories/     SQLAlchemy queries for one aggregate
models.py         ORM tables, one PostgreSQL schema per service
schemas/          request and response models, where a service has many (sandboxes)
seed.py           demo data
```

The gateway adds `ministries/` (one adapter per ministry system: railways, wildlife, immigration, citizen registry; the only code that knows their APIs), `pipeline/` (the policy checks), `tools.py` (MCP tool executors), `mcp_server.py` (partner tools) and `officer_mcp.py` (officer tools). The portal adds `citizen_ai/` (assistant runtime, agents, tools, guardrails, privacy, memory, persistence) and `officer_ai/` (ADK `Workflow` field-updates assistant).

Background jobs (webhook retries, the capacity scan, policy pushes, missing briefs) are `cg_common.jobs.Job`s. Each tick takes a PostgreSQL advisory lock named after the job, so with several copies of a service only one works per tick. By default they run inside the API process (`RUN_WORKERS=true`), which is how local dev and the single-host demo (`docker-compose.prod.yml`) run. `docker-compose.yml` sets `RUN_WORKERS=false` on the API containers and runs the jobs in `gateway-worker`, `gov-portal-api-worker` and `sovereign-agent-worker`, built from the same images; production does the same once it runs more than one copy of a service or heavier background work.

Nothing a request needs lives in process memory between requests: the citizen assistant rebuilds each turn's ADK session from the stored messages, and each process holds one Redis subscription for all of its open event streams (`cg_common.events`), so any copy of a service can serve any request.

Every government service answers `GET /healthz` (the process is up) and `GET /readyz` (its database, and Redis for the gateway and portal, answer; otherwise 503 with the names of the failed checks). Docker Compose health checks use `/readyz`.

The web apps use React Router views, TanStack Query hooks in `lib/queries.ts`, one fetch wrapper in `lib/api.ts`, and shadcn components in `components/ui`.

## 8. Database migrations

Each service owns one PostgreSQL schema and one Alembic history in `<package>/migrations`. `cg_common.migrations` holds the shared runner: `python -m cg_common.migrations <package> ...` (wrapped by `make migrate`) upgrades to the latest revision, and `require_current` makes each service refuse to start when its schema is behind. Docker Compose runs a `<service>-migrate` job before each service; any other platform should run the same command as a one-off job before rolling out a new version.

Each service's connections put its own schema first on the search path. Models are schema-qualified anyway; this only lets the A2A SDK's unqualified `tasks` table resolve to `sov.tasks`, which the sovereign migrations own (`A2ATask` in `models.py`).

To change a table: edit the model, run `make migration pkg=cg_gateway m="add partner tier"` against a database at the latest revision, review the generated `000N_*.py` file, then run `make migrate`. `tests/common/test_migrations.py` fails if any model differs from what its migrations build.

## 9. Configuration

All Python services read one `Settings` class (`cg_common.config`) from the environment or `.env`; `.env.example` lists every variable. Groups:

- Runtime: `APP_ENV`, `DATABASE_URL`, `CACHE_URL`, service URLs, `CORS_ORIGINS`, `RUN_WORKERS`
- Secrets: `INTERNAL_TOKEN_{PORTAL,GATEWAY,SOVEREIGN}`, `PORTAL_IDENTITY_KEY` and `PORTAL_IDENTITY_PUBLIC_KEY` (PEM, path or one line with `\n`), `PII_HASH_KEY` (user refs and sealing), `GOV_SIGNING_KEY` (ES256 PEM or path), `LOCAL_JWT_SECRET`
- Identity: `AUTH_PROVIDER`, `WSO2_*` URLs and client IDs (`.env.example` holds the local value `ceylongate-web`), `STAFF_MFA_*`
- Models: `{SOVEREIGN,OFFICER,CITIZEN}_MODEL_{PROVIDER,MODEL,URL}`, `GOOGLE_API_KEY`, `MODEL_ARMOR_*`
- Cinnamon as registered with the government: `HOTEL_AGENT_URL`, `HOTEL_CLIENT_ID`, `HOTEL_AGENT_ID`

The hotel agent has its own settings (`cg_hotel.config`), read only from `HOTEL_*` variables in `.env.hotel` (`.env.hotel.example` lists them). Its container gets only that file, so it never sees a government secret. Cinnamon is a demo partner with no identity provider of its own: testers sign in with one username and password, and the hotel signs its own sessions with `HOTEL_SESSION_SECRET`.

With `APP_ENV=production`, services refuse to start unless auth is WSO2, the PII key and the service's own internal secrets are set and not defaults, and a signing key is configured. Staff MFA is enforced separately by `STAFF_MFA_REQUIRED` (default `true`; the public demo sets it to `false`). Each service needs only its own secrets (`SERVICE_SECRETS` in `cg_common.config`): its own token, the tokens of the services that call it, and the portal identity key (private for the portal, public for the gateway and sovereign agent). `make internal-keys` prints a fresh set. One shared `.env` still gives every container every secret; for a pilot, give each container only its own lines.

Web apps read `NEXT_PUBLIC_*` variables at build time (the prefix is kept from an earlier Next.js version).

## 10. Testing

`tests/system.py` starts every service in-process, wires their HTTP clients to each other with ASGI transports, resets each schema in the `ceylongate_test` database (creating tables from the models for speed, which the migration check keeps honest) and pins the date in one place per service (`cg_portal.clock.today`, `cg_sandboxes.common.now_colombo`). Model calls are replaced with deterministic stubs. `tests/scenario/` runs the same 17-step walkthrough as `make scenario`, which instead drives running services over HTTP.

CI (`.github/workflows/ci.yml`) runs on pull requests and pushes to `main` and `dev/**`: ruff, the migration check and the full suite against PostgreSQL and Redis service containers, and lint, format check and build for both web apps.
