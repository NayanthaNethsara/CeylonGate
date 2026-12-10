# CeylonGate Technical Architecture Diagrams

Detailed Mermaid.js diagrams reflecting the implemented CeylonGate platform (`docker-compose.yml`, `cg_gateway`, `cg_sandboxes`, `cg_sovereign`, `cg_portal`, `cg_hotel`, `apps/ceylongate`, and `apps/cinnamon-concierge`).

> **Tip for DevFest Submission (`Architecture diagram` upload):** Open [mermaid.live](https://mermaid.live), paste **Diagram 1** (or export with `npx @mermaid-js/mermaid-cli -i docs/diagrams.md -o architecture.png`), and upload the resulting PNG or PDF (under 5 MB).

---

## 1. System Architecture, Network Segmentation & Open-Source Self-Hosted Stack

CeylonGate defaults to **`AI_STACK=self_hosted`** (`docker compose --profile selfhost up`), keeping all LLM reasoning, speech-to-text, safety screening, read-aloud TTS, and identity inside `gov-net` using open-weight and open-source software (Gemma 4, ShieldGemma 9B, Faster-Whisper, eSpeak NG, vLLM, and WSO2 Identity Server 7.0) with zero cross-border data egress under Sri Lanka's PDPA No. 9 of 2022. Setting `AI_STACK=google` switches inference to Google Gemini API, Google Cloud TTS, optional Google Cloud Model Armor, and WSO2 Asgardeo Cloud for hosted demos.

```mermaid
flowchart TB
  subgraph edge["edge-net (Public Edge & Clients)"]
    caddy["Caddy Reverse Proxy (TLS, HSTS, Blocks /internal, /local, /docs)"]
    web["apps/ceylongate :3000 (React 19 + Vite - Citizen, Consent, Staff, Admin, Auditor, Partner, /impact)"]
    cweb["apps/cinnamon-concierge :3001 (React 19 + Vite - Demo Partner Concierge & Live Fleet UI)"]
  end

  subgraph partner["partner-net (Isolated Partner Zone - .env.hotel Only, Zero Gov Secrets)"]
    hotel["hotel-agent :8100 (cg_hotel - Trip Planner, Vehicle Fleet & SSE Watcher)"]
  end

  subgraph gov["gov-net (Internal Government Network - Zero Public Direct Access)"]
    subgraph api["Stateless API Replicas (xN, RUN_WORKERS=false, /healthz & /readyz, DB-Rebuilt ADK Turns)"]
      gw["gateway :8000 xN (cg_gateway - Public MCP, A2A Proxy, 11-Step Pipeline, LKR Metering, SSE)"]
      portal["gov-portal-api :8030 xN (cg_portal - ADK Citizen LoopAgent + PiiVault, Officer Workflow, Assist, eSpeak NG)"]
      sov["sovereign-agent :8020 xN (cg_sovereign - Internal A2A Case Engine, YAML Rules, AI Briefs, ES256 JWS)"]
    end

    subgraph workers["Async Workers (Advisory-Locked Jobs & Stream Consumer Groups)"]
      gww["gateway-worker (Outbox Relay, Webhook Retries, Booking Reconciliation)"]
      ptw["portal-worker (Outbox Relay, Timers, Retention, Capacity Scan, Policy Push, Notifier)"]
      svw["sovereign-worker (Outbox Relay, Backfill Missing AI Briefs)"]
    end

    subgraph data["Data, Event Backbone & Observability"]
      pg[("PostgreSQL 16 (4 Isolated Schemas: gw, sbx, sov, portal - Splittable per DB; SHA-256 Audit Chain; Outbox)")]
      redis[("Redis 7 (Rate Limits, 30s SSE Tickets, Replay Buffer, Streams: cg.cases, cg.tasks, cg.notify, cg.dead)")]
      otel["OpenTelemetry (OTLP trace_id Correlation Across Services)"]
    end

    subgraph adapters["Ministry Integration Boundary (cg_gateway/ministries/ Typed Adapters)"]
      sbx["sandboxes :8010 (Prototype Today: Railways, Wildlife, Immigration, Citizen Registry)"]
      realMin["Live Ministry APIs + GovPay + SMS Gateways (1-to-1 Adapter Swap for Production Pilot)"]
    end

    subgraph selfhost["Self-Hosted Open-Source AI & Identity (--profile selfhost, Default AI_STACK=self_hosted)"]
      vllm["vLLM :8000 (google/gemma-4-31b-it - Reasoning & Briefs)"]
      gaudio["gemma-audio :8001 (google/gemma-4-e4b-it - Multilingual STT)"]
      whisper["whisper :8002 (faster-whisper-medium - CPU STT Fallback)"]
      shield["shieldgemma :8003 (google/shieldgemma-9b - Fail-Closed Safety)"]
      wso2is["wso2-is :9443 (WSO2 Identity Server 7.0 - Open-Source OIDC, OAuth 2.1, OBO, MFA)"]
    end
  end

  subgraph cloud["Optional Hosted Demo Stack (AI_STACK=google + WSO2 Asgardeo Cloud)"]
    gemini["Gemini API (gemma-4-31b-it, gemini-2.5-flash)"]
    gtts["Google Cloud TTS & Optional Model Armor"]
    asgardeo["WSO2 Asgardeo Cloud (OAuth 2.1 PKCE, RFC 8693 OBO, Staff MFA)"]
  end

  cweb --> caddy --> hotel
  web --> caddy
  caddy -- "Consent & Partner Portal" --> gw
  caddy -- "Citizen, Staff, Admin, Auditor" --> portal

  hotel -- "Public MCP + A2A + Consent + GET /events SSE (OAuth 2.1 / OBO)" --> gw
  portal -- "X-Internal-Token + ES256 X-Acting-Identity" --> gw
  portal -- "X-Internal-Token" --> sov
  gw -- "Internal A2A" --> sov
  gw -- "Typed Adapters" --> sbx
  sbx -. "1-to-1 Pilot Swap" .-> realMin

  gw & gww & portal & ptw & sov & svw & sbx --> pg
  gw & gww & portal & ptw & sov & svw --> redis
  gw & portal & sov -. "OTLP Spans" .-> otel

  portal & sov -. "AI_STACK=self_hosted (Zero Cross-Border Egress)" .-> vllm
  portal -. "Audio STT" .-> gaudio
  portal -. "STT Fallback" .-> whisper
  portal -. "Safety Check" .-> shield
  gw & portal & web & hotel -. "Local OIDC / OBO" .-> wso2is

  portal & sov & hotel -. "AI_STACK=google (Hosted Demo)" .-> gemini
  portal -. "Optional Cloud TTS / Armor" .-> gtts
  gw & portal & web & hotel -. "Optional Cloud IdP" .-> asgardeo
```

---

## 2. Gateway 11-Step Policy Pipeline & Trust Boundary

Every partner MCP tool call, partner A2A task, and citizen tool call executes `cg_gateway.pipeline.run_pipeline`. Partner calls pay metered LKR fees (`gw.meter_events`); citizen calls enter via `POST /internal/citizen/tools/{tool}` with a portal-signed ES256 `X-Acting-Identity`, skip partner-only checks, incur `0 LKR`, and remain protected by the `30%` citizen quota reserve.

```mermaid
flowchart TD
  partnerIn["Partner Caller (MCP Tool / A2A / Consent + OBO JWT + X-CG-Consent + Idempotency-Key)"] --> s1
  citizenIn["Citizen via Portal (POST /internal/citizen/tools/{tool} + X-Internal-Token + ES256 X-Acting-Identity)"] --> s4

  s1["1. authenticate (Valid JWT, Partner Mapping, MCP Resource Audience -> UNAUTHENTICATED / FORBIDDEN)"] --> s2
  s2["2. partner_status (Active Partner in gw.partners -> PARTNER_REVOKED / PARTNER_PENDING)"] --> s3
  s3["3. credential (Live Key, X-CG-Environment, IP Allowlist; Sandbox Keys Never Mutate -> KEY_REVOKED / KEY_EXPIRED / IP_NOT_ALLOWED)"] --> s4
  s4["4. service_enabled (gw.service_catalogue Kill Switch -> SERVICE_PAUSED)"] --> s5
  s5["5. scope (Scope Present on Token, Partner Grant & Key -> SCOPE_MISSING)"] --> s6
  s6["6. idempotency (Return Cached Result for Matching Idempotency-Key Before Re-Checking Consent/Limits)"] --> s7
  s7["7. consent (Verify X-CG-Consent + OBO sub Match + Single-Use Item + Pax/Fee Limits; Unseal Traveller Tokens -> CONSENT_INVALID)"] --> s8
  s8["8. rate_limit (Per-Partner Redis Token Bucket -> RATE_LIMITED)"] --> s9
  s9["9. identity_limit (Per-Traveller Run & Daily Limits Across All Channels -> IDENTITY_LIMIT)"] --> s10
  s10["10. quota (Enforce 30% Citizen Quota Reserve Until quota.release_hours -> NO_PARTNER_AVAILABILITY / BLOCK_CLOSED / RUN_CANCELLED)"] --> s11
  s11["11. execute (Call Typed Ministry Adapter -> cg_sandboxes)"]

  s11 -- "Success: Single Atomic PG Transaction" --> ok["Mark Consent Used + Store Idempotency + Record Fee (gw.meter_events) + Append SHA-256 Audit Chain (Advisory Lock) + Write Outbox"]
  s1 & s2 & s3 & s4 & s5 & s7 & s8 & s9 & s10 & s11 -- "Any Refusal: Roll Back" --> fail["Append refused:CODE Audit Entry + Return Structured Error {code, message, trace_id}"]
```

---

## 3. Partner Hybrid Flow: MCP ("Vending Machine") vs. A2A ("Office Clerk") & Live Fleet Sync

Licensed private businesses integrate once with CeylonGate: **MCP tools** act like a vending machine for instant deterministic lookups and bookings, while **A2A** acts like an office clerk for asynchronous, multi-step, human-in-the-loop decisions. Cinnamon Life proves this by combining its rooms and live-synced vehicle fleet with Railways, Wildlife, and Immigration in one guest flow.

```mermaid
sequenceDiagram
  autonumber
  participant Guest as Guest (Anna Muller)
  participant Hotel as Cinnamon Concierge & Fleet (cg_hotel)
  participant IdP as WSO2 IS / Asgardeo
  participant GW as CeylonGate Gateway (cg_gateway)
  participant Web as CeylonGate Consent UI (apps/ceylongate)
  participant SBX as Ministry Sandboxes (cg_sandboxes)
  participant SOV as Sovereign Agent (cg_sovereign)
  participant Officer as Immigration Officer (Workbench)

  Guest->>Hotel: Request 3-day Sri Lanka trip (Hotel + Kandy-Ella Train + Yala Safari + ETA)
  Hotel->>GW: MCP Discovery (railways.search_trains, wildlife.search_slots) [Agent Token]
  GW-->>Hotel: Schedules & Partner-Available Slots
  Hotel->>Hotel: Hold Cinnamon Room Locally

  Hotel->>IdP: RFC 8693 OBO Token Exchange (Guest Token + Agent Token)
  IdP-->>Hotel: OBO Token (act.sub)
  Hotel->>GW: POST /consents/requests (Items + Guest Passports)
  GW->>GW: Seal Passports (Fernet) -> Generate Opaque traveller_tokens
  GW-->>Hotel: consent_url + traveller_tokens (Raw Passports Never Returned)

  Guest->>Web: Open consent_url, Sign In & Approve Items
  Web->>GW: POST /consents/requests/{id}/approve

  Note over Hotel,SBX: Instant Transactional Pattern (MCP - Vending Machine)
  Hotel->>GW: MCP railways.book_seats + wildlife.book_permit (OBO + X-CG-Consent)
  GW->>GW: 11-Step Pipeline + Meter LKR Fees (gw.meter_events)
  GW->>SBX: Book Seats & Permit (Unsealed Docs)
  SBX-->>GW: PNR + Permit Reference
  GW-->>Hotel: Confirmed Bookings + fee_lkr + trace_id
  Hotel->>Hotel: _book_fleet_transfer (Schedule Cinnamon Pickup Timed to Train Departure)

  Note over Hotel,Officer: Complex Human-in-the-Loop Pattern (A2A - Office Clerk)
  Hotel->>GW: POST /a2a/sovereign (immigration.eta_application)
  GW->>SOV: Forward A2A Task with Unsealed Docs
  SOV->>SBX: Check Immigration Records & Watchlist
  SOV->>SOV: Run rules.yaml (Clean Travellers Auto-Approved; Flagged -> Gemma 4 CaseBrief)
  SOV-->>Officer: case.needs_officer via cg.cases Outbox -> Inbox Bell
  Officer->>SOV: Review AI Brief & Approve Case
  SOV->>SOV: Sign ES256 JWS Outcome + Emit case.updated on cg.cases
  GW->>Hotel: Signed Webhook (A2A Task Completed + Verifiable ES256 JWS)

  Note over Hotel,GW: Continuous Fleet Synchronization
  GW-->>Hotel: GET /events SSE (state.changed - Train Delay / Cancellation / Park Closure)
  Hotel->>Hotel: watcher.py -> fleet.apply_event (Auto-Replan Pickup Time or Reroute Ride)
```

---

## 4. Dual Google ADK Agent Architectures & Privacy Vault

Both government AI assistants run statelessly per request in `gov_portal_api`: every turn rebuilds its ADK session from PostgreSQL and stores no conversation state in process memory.

```mermaid
flowchart LR
  subgraph citizen["Citizen Multilingual Assistant (cg_portal/citizen_ai - ADK Workflow)"]
    cIn["Citizen Input (Text or Audio in si / ta / en / singlish)"] --> stt["Voice STT (Gemma 4 E4B / Whisper or Gemini 2.5 Flash, temp=0.0 JSON)"]
    stt --> cGuardIn["Input Guardrails (Regex + Fail-Closed ShieldGemma / Model Armor)"]
    cGuardIn --> vault["PiiVault (Replace NIC, Passport, Phone -> SELF, PII Tokens; Sealed in Session)"]
    vault --> loop["ADK Workflow graph (edges in code)"]

    subgraph adkLoop["Inside the citizen Workflow"]
      router["citizen_router (one word)"]
      rail["railways_node"]
      wild["wildlife_node + requests"]
      acct["account_node + requests"]
      trip["trip_node (every tool)"]
      chat["chat_node (no tools)"]
      ver["response_verifier (checks the reply against the service results)"]
      router --> rail & wild & acct & trip & chat
      rail & wild & acct & trip & chat --> ver
      ver -- "FIX (once)" --> rail & wild & acct & trip & chat
    end

    loop --> cGuardOut["Output Guardrails (Regex + ShieldGemma / Model Armor + Scrubbing)"]
    cGuardOut --> pending["Write Actions Stage Sealed CitizenPendingAction (Fernet) - Never Auto-Execute"]
    pending -- "Explicit Citizen Confirm Tap" --> gwExec["Gateway /internal/citizen/tools/{tool} (0 LKR)"]
    cGuardOut -. "Optional Read-Aloud" .-> tts["PII-Scrubbed TTS (eSpeak NG Self-Hosted or Google Cloud TTS)"]
  end

  subgraph officer["Officer Field Updates Assistant (cg_portal/officer_ai - ADK Workflow Graph)"]
    oIn["Officer Message (si / ta / en) + Live Field State"] --> oGuardIn["screen_input (Injection Patterns + ShieldGemma / Model Armor)"]
    oGuardIn -- "Blocked" --> oRefuse["refuse (Fixed Localized Reply)"]
    oGuardIn -- "Allowed" --> oRouter["officer_router (LlmAgent)"]
    oRouter --> draft["drafting_node (Lookups + Draft Tools Only, Never Publishes)"]
    oRouter --> lookup["lookup_node (Read-Only Live State)"]
    oRouter --> chat["chat_node (No Tools)"]
    oRouter --> oos["out_of_scope (Fixed Reply, No Model)"]
    draft & lookup --> oVer["officer_verifier (Validates Grounded Booking Counts & Constraints)"]
    oVer -- "fix" --> draft
    oVer -- "done" --> oGuardOut["screen_output (Prompt-Leak Check + Safety Classifier)"]
    chat --> oGuardOut
    oGuardOut --> oConfirm["Officer Reviews Grounded Draft & Affected Bookings -> Explicit Publish to Gateway"]
  end
```

---

## 5. Closed-Loop Disruption Fan-Out & Transactional Outbox

When a warden closes a park block or a railway supervisor cancels a train, one atomic gateway transaction triggers reliable outbox delivery across Redis Streams (`cg.cases`, `cg.tasks`, `cg.notify`, `cg.dead`) so citizens, assisting counter officers, partner webhooks, and partner vehicle fleets all update together.

```mermaid
flowchart LR
  op["Warden / Supervisor Action (ADK Field Updates, Manual UI, or Officer MCP)"] --> gwState["Gateway /internal/state-changes (Update Sandbox + Audit Chain + Outbox in 1 TX)"]
  gwState --> relay["Outbox Relay Job (1s Tick, PG Advisory Lock)"]
  relay --> streams["Redis Streams (cg.cases, cg.tasks, cg.notify -> cg.dead after 5 Failures)"]

  streams -- "portal-tasks Consumer Group" --> pTasks["CitizenTask + Deterministic One-Tap Choices (Move Block / Refund / Cancel)"]
  pTasks --> timers["portal.timers Job (3-Day Citizen Reminder, 7-Day Expiry, 2-Working-Day Officer Escalation on 2026 Holiday Calendar)"]
  pTasks --> pNotify["portal-notifier (Email + 134-Char Unicode SMS, PII-Scrubbed)"]

  streams -- "portal-officers Consumer Group" --> oInbox["Counter Officer Inbox (For Bookings Created via Assist a Citizen assisted_by)"]

  streams -- "gateway-cases Consumer Group" --> wh["Signed Partner Webhook (booking.disrupted / refund.decided with Retries)"]

  gwState -- "Redis Pub/Sub -> GET /events SSE" --> fleetWatch["Cinnamon Fleet Watcher (Auto-Replan Station/Park Transfers & Update UI)"]
```

---

## 6. Sovereign A2A Case Lifecycle (`cg_sovereign/state.py`)

Complex government services (Immigration ETAs and group safari permits) use `a2a-sdk` with a checked state machine where deterministic YAML rules decide eligibility and AI only drafts advisory briefs. If the AI model is unavailable, cases still reach the officer cleanly and briefs backfill later.

```mermaid
stateDiagram-v2
  [*] --> submitted : Partner or Citizen A2A SendMessage
  submitted --> working : Sovereign Worker Claims Case

  working --> completed : Policy Auto-Approved ETA (All Travellers Clean, Signed ES256 JWS)
  working --> input_required : Missing Accommodation (ETA) or Warden Counter-Offer (Group Permit)
  input_required --> working : Partner or Citizen Submits Clarification / Acceptance

  working --> awaiting_officer : Flagged ETA or Group Permit (Gemma 4 Brief Drafted; Degrades Safely if AI Offline)
  awaiting_officer --> input_required : Officer Requests Additional Info (Records Asking Officer)
  awaiting_officer --> completed : Officer Approves (Override Note Required if Disagreeing with AI; Signed ES256 JWS)
  awaiting_officer --> rejected : Officer Rejects (Signed ES256 JWS + Reason Emitted via cg.cases)

  completed --> [*]
  rejected --> [*]
```

### Open-Source & Self-Hosted PDPA Sovereignty Matrix

| Capability | `AI_STACK=self_hosted` (Default, Open-Source / Open-Weight) | `AI_STACK=google` (Hosted Demo Mode) |
|---|---|---|
| Reasoning & ADK Agents | `vLLM` serving `google/gemma-4-31b-it` inside `gov-net` | Gemini API (`gemma-4-31b-it`) |
| Voice Input (STT) | `google/gemma-4-e4b-it` with CPU `faster-whisper-medium` fallback | Gemini API (`gemini-2.5-flash`) |
| Input / Output Safety | Deterministic regex + `google/shieldgemma-9b` (fail-closed) | Deterministic regex + optional Google Cloud Model Armor |
| Read-Aloud Output (TTS) | Browser `speechSynthesis` + local `espeak-ng` WAV (PII-scrubbed) | Browser `speechSynthesis` + Google Cloud TTS MP3 |
| Identity, OAuth 2.1 & MFA | Self-hosted `WSO2 Identity Server 7.0` (`wso2-is:9443`) | WSO2 Asgardeo Cloud |
| Data & Messaging Core | `PostgreSQL 16` + `Redis 7` + `FastAPI` + `FastMCP` + `A2A SDK` | Same open-source core (`gov-net`) |
| Cross-Border Egress | Zero (all citizen PII and inference stay in-country) | Tokenized prompts only (`PiiVault` masks raw NICs/phones/passports) |

---

## 7. Horizontal Scaling, High Availability & Live Ministry Swap Blueprint

Every scaling primitive below is already implemented in the repository (`RUN_WORKERS=false` split, `cg_common.jobs` advisory locks, Redis Streams consumer groups with `processed_events` deduplication, isolated PostgreSQL schemas with independent Alembic migrations, and `cg_gateway/ministries/` typed adapters).

```mermaid
flowchart LR
  subgraph webTier["Stateless API Tier (Scale to xN Replicas)"]
    lb["Caddy / Load Balancer"] --> api1["gateway / gov-portal-api / sovereign-agent (Replica 1, RUN_WORKERS=false)"]
    lb --> apiN["gateway / gov-portal-api / sovereign-agent (Replica N, RUN_WORKERS=false)"]
    api1 & apiN -. "Zero In-Memory Session State (ADK Rebuilt from DB, SSE via Redis Pub/Sub)" .-> sharedBus
  end

  subgraph workerTier["Worker Tier (Scale to xN Replicas)"]
    w1["*-worker Replica 1"]
    wN["*-worker Replica N"]
    w1 & wN -- "cg_common.jobs PG Advisory Lock (Only 1 Replica Runs Each Cron Tick)" --> cron["Timers, Retention, Capacity Scan, Policy Push, Booking Reconciliation"]
    w1 & wN -- "Redis Consumer Groups (Parallel Stream Processing + processed_events Dedupe)" --> sharedBus["Redis Streams & Pub/Sub (cg.cases, cg.tasks, cg.notify, cg.dead DLQ)"]
  end

  subgraph dataTier["Isolated Schema Tier (Ready to Split per Service DB)"]
    pgAll[("PostgreSQL 16 Today: Schemas gw, sbx, sov, portal (Separate Alembic Histories)")]
    pgSplit[("Production Split: Dedicated DB Instances + Read Replicas per Service")]
    pgAll -. "Zero Cross-Schema Joins -> Clean Split" .-> pgSplit
  end

  subgraph ministryTier["Ministry & Provider Swap (cg_gateway/ministries/ + notifications/)"]
    adapters["Typed Gateway Adapters (railways.py, wildlife.py, immigration.py, registry.py)"]
    adapters -- "Prototype Today" --> sandboxes["cg_sandboxes :8010"]
    adapters -. "Production Pilot (No Gateway Pipeline or MCP/A2A Contract Change)" .-> liveGov["Live Ministry REST APIs + GovPay / LankaPay + Local SMS/Email Providers"]
  end

  api1 & apiN --> pgAll
  api1 & apiN --> adapters
```
