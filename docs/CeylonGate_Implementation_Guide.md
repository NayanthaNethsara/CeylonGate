# CeylonGate — Implementation Guide

This is the build specification for CeylonGate. It is written for the team and for coding agents working on the repository. Read it together with `CeylonGate_Concept.md`, which describes the behaviour and the story, and the **CeylonGate Government UI** design canvas, which shows every screen. This document describes how to build it.

**Version 2 changes (all included below):** web apps only (no mobile app); one sign-in page for citizens, staff and partners; an officer home with a task inbox; staff, roles and permissions management; services and policies management with two-person approval and a per-service on/off switch; partner API keys per agent with sandbox and production environments; a new delegated service for group safari permits; closure refunds handled by wardens; and a "who used your data" view for citizens.

Where this guide says **MUST**, treat it as a requirement. Where it says **SHOULD**, follow it unless there is a clear reason not to, and write the reason down in `docs/decisions.md`.

---

## 0. How to use this guide with the existing code

The project is already partly implemented. Do not start over. Move the existing code toward the structure in this guide step by step, keeping something runnable at every step.

### 0.1 Migration procedure

| Step | Action | Output |
|---|---|---|
| 1 | Inventory the existing code: services, endpoints, models, frontend views, how auth works today | `docs/migration/inventory.md` |
| 2 | Map each existing piece to a target location in section 3 (repository structure) | A table: existing path → target path → keep / adapt / replace |
| 3 | Create the shared foundation first: `packages/cg_common` (config, model factory, cache client, telemetry, auth verification, event publishing) | Shared package, imported by all services |
| 4 | Add OpenTelemetry and the config system to existing services before moving logic | Every service traces and reads config from env |
| 5 | Move services one at a time into the target layout, in this order: sandboxes → gateway → MCP tools → sovereign agent → gov portal API → hotel agent → web | Each move ends with tests passing |
| 6 | Replace any direct calls between partner code and ministry data with calls through the gateway | No bypass paths remain |
| 7 | Delete dead code only after its replacement passes the scenario test (section 18.3) | Clean repository |

### 0.2 Rules for the migration

- Keep the scenario script (`scripts/run_scenario.py`) working from step 4 onward. Run it after every change.
- Any existing rideshare, vehicle, or other scenario code is out of scope. Move it to `archive/` rather than deleting it on day one.
- If existing code conflicts with a **MUST** in this guide, the guide wins. If it conflicts with a **SHOULD**, decide and record it.

---

## 1. Summary and principles

CeylonGate is a governed national layer that lets AI agents use government services safely. Private partners combine several government services with their own. Officers keep control of decisions that need judgment. Citizens use the same services free in Sinhala and Tamil.

### 1.1 Non-negotiable principles

| # | Principle | What it means in code |
|---|---|---|
| P1 | One front door | Every external call goes through the gateway. Partners never reach sandboxes or the sovereign agent directly. |
| P2 | Two identities on every action | Every booking or delegated task carries a user identity and a partner agent identity. Missing either means refusal. |
| P3 | Consent is specific | A consent has a scope, a purpose, limits and an expiry. The gateway checks all four on every call. |
| P4 | Decisions are deterministic, explanations are AI | Policy rules decide outcomes. Models parse input, write briefs and explain. A model never approves anything on its own. |
| P5 | People decide where it matters | Flagged cases, published state changes, capacity changes and partner onboarding require a human action. |
| P6 | Outcome only for sensitive services | Partners receive outcomes and reference numbers, never internal records. |
| P7 | Everything is recorded | Every action is written to a hash-linked audit log with a trace ID. |
| P8 | Swappable dependencies | Models, cache and auth provider are chosen by config only. No code change is needed to switch. |
| P9 | No personal data in telemetry | Spans and logs carry hashed references, never names, passport numbers or prompt content on the government side. |
| P10 | Honest mocks | Ministry back ends are sandboxes. The UI and README say so. |
| P11 | Least privilege for people | Every staff action is checked against the staff member's role and department. Menus show only allowed tools, and the API enforces the same rules. |
| P12 | Two people for rule changes | A policy or fee change needs a proposer and a different approver, and takes effect on a set date. |

---

## 2. Architecture

### 2.1 Components

```mermaid
flowchart LR
    subgraph Partner[Outside government]
        HW[Hotel web UI]
        HA[hotel-agent<br/>ADK + Gemini]
    end
    subgraph Gov[Inside government]
        GW[gateway<br/>policy, MCP, A2A proxy, SSE]
        SA[sovereign-agent<br/>ADK + A2A]
        GP[gov-portal-api<br/>officers, admin, citizen]
        SB[sandboxes<br/>immigration, railways, wildlife]
        IS[WSO2 Identity Server]
        DB[(PostgreSQL)]
        RC[(Redis / Valkey)]
    end
    WEB[web<br/>all views]
    OT[OTel Collector → Jaeger / Cloud Trace]

    HW --> HA
    HA -- MCP + A2A --> GW
    GW -- A2A push / queries --> HA
    GW --> SB
    GW --> SA
    SA --> SB
    GP --> GW
    WEB --> GP
    WEB --> HW
    GW --> IS
    GW --> DB
    GW --> RC
    SA --> DB
    GP --> DB
```

### 2.2 Services and ports

| Service | Port | Exposed to | Purpose |
|---|---|---|---|
| `gateway` | 8000 | Partners, gov-portal-api | Policy pipeline, MCP endpoint, A2A proxy, consent API, SSE events, partner webhooks |
| `sandboxes` | 8010 | Gateway and sovereign agent only | Mock ministry data and actions |
| `sovereign-agent` | 8020 | Gateway only | A2A server for sensitive services, case store, policy engine, briefs |
| `gov-portal-api` | 8030 | Web | Officer, supervisor, admin, auditor and citizen endpoints |
| `hotel-agent` | 8100 | Hotel web UI, gateway (for government-to-partner A2A) | Partner agent, A2A client and server, webhook receiver |
| `web` | 5173 | Browser | One React web app (desktop first, responsive) with all portals: sign-in, citizen, officer, administration, partner portal, consent page |
| `postgres` | 5432 | Internal | Source of truth |
| `redis` | 6379 | Internal | Rate limits, revocation cache, event pub/sub |
| `wso2-is` | 9443 | Gateway, hotel-agent, web | Identity, agent identities, OAuth tokens, consent |
| `otel-collector` | 4317 / 4318 | All services | Receives traces and logs |
| `jaeger` | 16686 | Developers | Trace UI in local development |

### 2.3 Trust boundaries

| Boundary | Rule |
|---|---|
| Internet → gateway | Bearer token from WSO2 required on every route except `/.well-known/*` and `/healthz` |
| Gateway → sandboxes / sovereign agent | Internal network only. Service token (`INTERNAL_SERVICE_TOKEN`) required. Never exposed publicly. |
| Gateway → hotel-agent | Signed requests (section 7.9). The hotel agent verifies the signature. |
| Web → gov-portal-api | Demo role session (pre-seeded profiles). Real login is out of scope. |

---

## 3. Repository structure

```
ceylongate/
├── README.md
├── docs/
│   ├── CeylonGate_Concept.md
│   ├── CeylonGate_Implementation_Guide.md
│   ├── decisions.md                 # short records of design decisions
│   ├── migration/inventory.md
│   └── demo-script.md
├── packages/
│   └── cg_common/                   # shared Python package, installed in every service
│       ├── config.py                # settings from env (pydantic-settings)
│       ├── models.py                # get_model(role) factory
│       ├── cache.py                 # Redis/Valkey client wrapper
│       ├── telemetry.py             # OpenTelemetry setup
│       ├── auth.py                  # token verification (wso2 | local)
│       ├── events.py                # publish/subscribe helpers
│       ├── audit.py                 # hash-chain append + verify
│       ├── ids.py                   # ID generation and hashing helpers
│       └── schemas/                 # shared Pydantic schemas
├── services/
│   ├── gateway/
│   │   ├── app/
│   │   │   ├── main.py
│   │   │   ├── pipeline/            # partner, consent, limits, quota, audit, meter, publish
│   │   │   ├── mcp/                 # FastMCP server and tool definitions
│   │   │   ├── a2a_proxy/           # A2A routing to sovereign agent
│   │   │   ├── consent/             # consent request and approval API
│   │   │   ├── partners/            # partner registry, credentials, webhooks, outbound A2A
│   │   │   ├── events/              # SSE endpoint
│   │   │   └── fees.yaml
│   │   └── tests/
│   ├── sandboxes/
│   │   ├── app/
│   │   │   ├── immigration/
│   │   │   ├── railways/
│   │   │   └── wildlife/
│   │   ├── seed/                    # seed data (JSON/YAML)
│   │   └── tests/
│   ├── sovereign_agent/
│   │   ├── app/
│   │   │   ├── agent.py             # ADK agent definition
│   │   │   ├── a2a_server.py        # A2A exposure, Agent Card
│   │   │   ├── policy/              # deterministic rules + rules.yaml
│   │   │   ├── cases/               # case store and state machine
│   │   │   ├── briefs/              # case brief generation
│   │   │   └── signing.py           # signed outcomes (JWS)
│   │   └── tests/
│   ├── gov_portal_api/
│   │   ├── app/
│   │   │   ├── admin/               # partner onboarding, revoke
│   │   │   ├── command_box/         # officer text → StateChange
│   │   │   ├── workbench/           # case queue and decisions
│   │   │   ├── supervisor/          # demand suggestions
│   │   │   ├── auditor/             # overrides, audit verification
│   │   │   ├── staff/               # staff, roles, permissions, tasks inbox
│   │   │   ├── policies/            # service catalogue, policy changes, scheduler
│   │   │   └── citizen/             # voice assistant, bookings, data log, consents
│   │   └── tests/
│   └── hotel_agent/
│       ├── app/
│       │   ├── agent.py             # ADK planner on Gemini
│       │   ├── mcp_client.py
│       │   ├── a2a_client.py        # calls sovereign agent via gateway
│       │   ├── a2a_server.py        # answers government queries
│       │   ├── webhook.py           # receives pushes from gateway
│       │   ├── rooms.py             # the hotel's own room system (mock)
│       │   └── api.py               # endpoints for hotel web UI
│       └── tests/
├── web/
│   └── src/
│       ├── app/                     # routes, layout, role switcher
│       ├── views/
│       │   ├── login/
│       │   ├── citizen/             # assistant, bookings, data log
│       │   ├── staff/               # my work, command box, workbench, capacity
│       │   ├── admin/               # partners, staff, policies, oversight
│       │   ├── partner/             # overview, keys
│       │   ├── consent/
│       │   └── hotel/               # demo partner site (outside government)
│       ├── components/
│       └── lib/                     # api clients, SSE hook, telemetry
├── evals/
│   ├── cases/                       # golden prompts per model role
│   └── run_evals.py
├── scripts/
│   ├── run_scenario.py              # full end-to-end story, headless
│   ├── seed.py
│   └── verify_audit.py
├── infra/
│   ├── docker-compose.yml
│   ├── otel-collector.yaml          # local: Jaeger exporter
│   ├── otel-collector.gcp.yaml      # cloud: Google Cloud exporter
│   ├── wso2/                        # setup notes and exported config
│   └── cloudrun/                    # deploy scripts per service
├── archive/                         # old out-of-scope code
├── .env.example
└── pyproject.toml                   # uv workspace
```

### 3.1 Tooling

| Area | Choice |
|---|---|
| Python | 3.12, managed with `uv` as a workspace (one `pyproject.toml` at the root, one per service) |
| Python libraries | FastAPI, Pydantic v2, pydantic-settings, SQLAlchemy 2 (async) + Alembic, httpx, redis-py, `google-adk`, `a2a-sdk`, `mcp` (FastMCP), `google-genai`, `google-cloud-speech`, `google-cloud-texttospeech`, `python-jose` or `joserfc`, OpenTelemetry SDK and instrumentations |
| Frontend | React, Vite, TypeScript, Tailwind, TanStack Query, native `EventSource` for SSE |
| Lint and format | `ruff`, `mypy` (strict on `cg_common`), ESLint, Prettier |
| Tests | `pytest`, `pytest-asyncio`, Playwright for one UI smoke test |

---

## 4. Configuration and swappable dependencies

### 4.1 Settings

All settings come from environment variables, read by `cg_common/config.py` with pydantic-settings. No service reads `os.environ` directly.

| Variable | Example | Used by | Notes |
|---|---|---|---|
| `ENV` | `local` / `cloud` | all | Switches collector config and some defaults |
| `DATABASE_URL` | `postgresql+asyncpg://cg:cg@postgres:5432/cg` | all backend | |
| `CACHE_URL` | `redis://redis:6379/0` | all backend | Valkey uses the same scheme |
| `AUTH_PROVIDER` | `wso2` / `local` | gateway, hotel-agent | `local` uses a built-in JWT issuer with identical claims, for development |
| `WSO2_BASE_URL` | `https://wso2-is:9443` | gateway, hotel-agent | |
| `WSO2_JWKS_URL` | `https://wso2-is:9443/oauth2/jwks` | gateway | |
| `WSO2_ISSUER` | `https://wso2-is:9443/oauth2/token` | gateway | |
| `INTERNAL_SERVICE_TOKEN` | random string | gateway, sandboxes, sovereign-agent | Internal calls only |
| `GOV_SIGNING_KEY` | path to ES256 private key | sovereign-agent, gateway | Signs outcomes and outbound pushes |
| `SOVEREIGN_MODEL_PROVIDER` | `gemini` / `vllm` | sovereign-agent | |
| `SOVEREIGN_MODEL` | `gemini-3.8-flash` | sovereign-agent | A Gemma ID when switching |
| `SOVEREIGN_MODEL_URL` | `https://gemma-xyz.run.app/v1` | sovereign-agent | Only for `vllm` |
| `OFFICER_MODEL_PROVIDER` / `_MODEL` / `_MODEL_URL` | as above | gov-portal-api | Command Box, supervisor text |
| `CITIZEN_MODEL_PROVIDER` / `_MODEL` / `_MODEL_URL` | as above | gov-portal-api | Citizen planner |
| `PARTNER_MODEL` | `gemini-3.8-flash` | hotel-agent | Always Gemini |
| `GOOGLE_API_KEY` | key | services using Gemini API | |
| `GOOGLE_CLOUD_PROJECT` | project ID | speech services, cloud exporter | |
| `STT_LANGUAGES` | `si-LK,ta-IN,en-US` | gov-portal-api | |
| `TTS_MODEL` | Gemini-TTS model name | gov-portal-api | |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://otel-collector:4317` | all | |
| `OTEL_SERVICE_NAME` | `gateway` | all | Set per service |
| `OTEL_CAPTURE_CONTENT` | `false` | all | Must stay `false` outside local debugging |
| `CITIZEN_QUOTA_RATIO` | `0.3` | gateway | Share of seats/permits reserved for citizens |
| `QUOTA_RELEASE_HOURS` | `48` | gateway | Hours before departure when unused citizen quota opens to all |

### 4.2 Model factory

Every agent gets its model from one function. No agent names a model in code.

```python
# packages/cg_common/models.py
from google.adk.models.lite_llm import LiteLlm
from cg_common.config import settings

def get_model(role: str):
    """role: SOVEREIGN | OFFICER | CITIZEN | PARTNER"""
    provider = settings.model_provider(role)   # "gemini" | "vllm"
    name = settings.model_name(role)
    if provider == "gemini":
        return name                              # ADK native; also serves Gemma IDs via Gemini API
    if provider == "vllm":
        return LiteLlm(model=f"openai/{name}", api_base=settings.model_url(role))
    raise ValueError(f"Unknown provider {provider} for {role}")
```

Switching stages:

| Stage | Government-side roles | Partner role |
|---|---|---|
| Development | `gemini` + `gemini-3.8-flash` | `gemini-3.8-flash` |
| Gemma check | `gemini` + a Gemma 4 model ID from AI Studio | unchanged |
| Sovereign demo | `vllm` + self-hosted Gemma 4 URL | unchanged |

Rules that keep the swap safe:

- Every model call that feeds a decision or a UI action MUST use structured output with a Pydantic schema. Parse and validate the result. On validation failure, retry once with the validation error in the prompt, then fall back to a safe default (for example "could not understand, please rephrase").
- Each agent SHOULD have five tools or fewer.
- Government-side agents MUST NOT use Gemini-only built-in tools (Google Search grounding, code execution).
- Prompts live in files next to the agent (`prompts/*.md`), not inline in code, so they can be tuned per model.

### 4.3 Cache client

`cg_common/cache.py` wraps `redis.asyncio.Redis.from_url(settings.CACHE_URL)`. Services use only these functions:

| Function | Purpose |
|---|---|
| `rate_limit_take(key, capacity, refill_per_sec) -> bool` | Token bucket (Lua script for atomicity) |
| `revocation_get(partner_id) -> bool | None` | Cached revocation flag |
| `revocation_set(partner_id, revoked: bool)` | Set on admin action |
| `publish(channel, event)` / `subscribe(channel)` | Event pub/sub |

PostgreSQL stays the source of truth. If the cache is down or returns nothing for a revocation check, the gateway MUST read `partners.status` from PostgreSQL. A cache failure must never allow a revoked partner through.

### 4.4 Auth provider switch

`cg_common/auth.py` exposes `verify_token(token) -> Principal`. With `AUTH_PROVIDER=wso2` it validates against WSO2 JWKS. With `local` it validates tokens issued by `scripts/dev_tokens.py`, which produces the same claims. Business code only sees `Principal` (section 6.4).

---

## 5. Data model (PostgreSQL)

All tables use `id` text primary keys with a prefix (`ptr_`, `cns_`, `bkg_`, `case_`, …) generated by `cg_common/ids.py`. All timestamps are `timestamptz` in UTC. Personal identifiers (passport numbers, NIC numbers, names) are stored only in sandbox tables. Gateway tables store `user_ref`, a keyed hash: `HMAC-SHA256(PII_HASH_KEY, normalised_identifier)`.

### 5.1 Gateway schema (`gw`)

| Table | Key columns | Notes |
|---|---|---|
| `partners` | `id`, `name`, `status` (`pending`/`active`/`revoked`), `wso2_client_id`, `agent_card_url`, `webhook_url`, `webhook_public_key`, `scopes` (text[]), `rate_limit_per_min`, `created_at`, `approved_by`, `approved_at` | One row per partner organisation |
| `partner_applications` | `id`, `partner_name`, `requested_scopes`, `contact`, `ai_summary` (jsonb), `status`, `decided_by`, `decided_at`, `decision_note` | Admin onboarding queue |
| `consent_requests` | `id`, `partner_id`, `user_ref`, `purpose`, `items` (jsonb), `status` (`pending`/`approved`/`denied`/`expired`), `created_at` | Created by partner, approved by user |
| `consents` | `id`, `request_id`, `partner_id`, `user_ref`, `scopes` (text[]), `purpose`, `limits` (jsonb), `used` (jsonb), `expires_at`, `revoked_at` | Active consent. `limits` holds specifics such as train, date, pax, max amount |
| `bookings` | `id`, `service` (`railways`/`wildlife`), `sandbox_ref`, `partner_id` (null for citizen), `channel` (`partner`/`citizen`), `user_ref`, `traveller_refs` (text[]), `consent_id`, `status`, `created_at` | Mirror of sandbox bookings for policy and billing |
| `meter_events` | `id`, `partner_id`, `channel`, `service`, `action`, `fee_lkr` (int), `ref_id`, `trace_id`, `created_at` | Zero-fee rows for citizen calls |
| `audit_log` | `seq` (bigserial), `id`, `ts`, `actor_type` (`partner_agent`/`user`/`officer`/`system`), `actor_id`, `on_behalf_of` (user_ref), `action`, `resource`, `outcome`, `details` (jsonb, no PII), `trace_id`, `prev_hash`, `row_hash` | Append-only. No UPDATE or DELETE grants for the app role |
| `a2a_routes` | `task_id`, `partner_id`, `consent_id`, `skill`, `status`, `push_url`, `created_at`, `completed_at` | Gateway view of delegated tasks for billing and push |
| `idempotency_keys` | `key`, `partner_id`, `response_hash`, `created_at` | Prevents duplicate bookings on retries |
| `partner_credentials` | `id`, `partner_id`, `name`, `environment` (`sandbox`/`production`), `wso2_client_id`, `scopes` (text[], subset of the partner's granted scopes), `ip_allowlist` (cidr[]), `expires_at`, `last_used_at`, `created_by`, `revoked_at` | One row per agent key. The secret is never stored here; WSO2 holds it and shows it once |
| `webhook_deliveries` | `id`, `partner_id`, `event_type`, `status_code`, `attempt`, `delivered_at`, `trace_id` | Delivery log shown in the partner portal |
| `partner_users` | `id`, `partner_id`, `email`, `role` (`owner`/`developer`/`finance`), `wso2_user_id` | People who use the partner portal |
| `service_catalogue` | `service_id`, `name`, `owner_department`, `exposure` (`mcp`/`a2a`), `scopes`, `human_decision_rule`, `enabled` (bool), `disabled_reason`, `updated_by`, `updated_at` | Drives the per-service on/off switch and the partner service list |

### 5.2 Sovereign agent schema (`sov`)

| Table | Key columns | Notes |
|---|---|---|
| `cases` | `id`, `a2a_task_id`, `partner_id`, `skill` (`eta_application`), `state` (`submitted`/`working`/`input_required`/`awaiting_officer`/`completed`/`rejected`), `travellers` (jsonb, encrypted or sandbox refs only), `flags` (jsonb), `brief` (jsonb), `recommendation`, `decision`, `decided_by`, `override` (bool), `outcome_jws`, `sla_due_at`, `trace_id`, timestamps | One case per A2A task |
| `case_events` | `id`, `case_id`, `from_state`, `to_state`, `actor`, `note`, `ts`, `trace_id` | Timeline for the workbench and dashboard |
| `pending_queries` | `id`, `case_id`, `query_type` (`proof_of_accommodation`, …), `fields`, `asked_at`, `answered_at`, `answer` (jsonb) | Questions sent to the partner |

### 5.3 Gov portal schema (`portal`)

| Table | Key columns | Notes |
|---|---|---|
| `state_changes` | `id`, `officer_id`, `raw_text`, `language`, `parsed` (jsonb), `status` (`draft`/`confirmed`/`cancelled`), `published_at` | Command Box history |
| `suggestions` | `id`, `type` (`add_carriage`), `target`, `evidence` (jsonb), `ai_text`, `status` (`open`/`approved`/`declined`), `decided_by`, `decided_at` | Supervisor queue |
| `departments` | `id`, `name` (`wildlife`, `immigration`, `railways`, `platform`) | |
| `offices` | `id`, `department_id`, `name` (Yala, Battaramulla, Kandy, …) | |
| `staff` | `id`, `name`, `email`, `department_id`, `office_id`, `role`, `wso2_user_id`, `mfa_enabled`, `status` (`invited`/`active`/`suspended`), `last_active_at` | Replaces `officers` |
| `roles` | `role` (`warden`, `immigration_officer`, `railways_supervisor`, `dept_admin`, `platform_admin`, `auditor`), `description` | Fixed set, seeded |
| `role_permissions` | `role`, `permission`, `scope_rule` (`own_actions`/`own_department`/`all`) | Seeded from the permission table in section 11.9 |
| `tasks` | `id`, `type` (`group_permit`, `closure_refund`, `closure_review`, `eta_case`, `capacity_suggestion`, `policy_approval`), `department_id`, `office_id`, `assigned_role`, `ref_id`, `title`, `ai_summary`, `due_at`, `status` (`open`/`done`), `done_by`, `trace_id` | One inbox for every human-in-the-loop item; feeds "My work" |
| `policy_values` | `key` (e.g. `citizen_quota.wildlife`), `value` (jsonb), `version`, `effective_from`, `set_by_change_id` | Current and scheduled values; the gateway reads the value in effect |
| `policy_changes` | `id`, `key`, `old_value`, `new_value`, `effective_from`, `reason`, `proposed_by`, `proposed_at`, `status` (`pending`/`approved`/`sent_back`), `decided_by`, `decided_at` | `decided_by` MUST differ from `proposed_by` (database check constraint) |

### 5.4 Sandboxes schema (`sbx`)

| Table | Key columns |
|---|---|
| `imm_travellers` | `passport_no`, `nationality`, `full_name`, `dob`, `passport_expiry` |
| `imm_visit_history` | `passport_no`, `name_on_record`, `entry_date`, `exit_date`, `compliant` (bool) |
| `imm_watchlist` | `passport_no`, `reason` (seed one test entry only) |
| `imm_etas` | `eta_no`, `passport_no`, `status`, `valid_from`, `valid_until`, `case_id` |
| `rail_trains` | `train_no`, `name`, `origin`, `destination`, `depart_time`, `arrive_time`, `classes` |
| `rail_runs` | `run_id`, `train_no`, `date`, `class`, `capacity`, `citizen_quota`, `booked_partner`, `booked_citizen`, `carriages` |
| `rail_bookings` | `pnr`, `run_id`, `seats`, `traveller_ids`, `channel`, `status` |
| `wl_parks` | `park_id` (`yala`), `name` |
| `wl_blocks` | `block_id`, `park_id`, `name`, `status` (`open`/`closed`), `closed_from`, `closed_to`, `reason` |
| `wl_slots` | `slot_id`, `block_id`, `date`, `session` (`morning`/`afternoon`), `capacity`, `citizen_quota`, `booked_partner`, `booked_citizen` |
| `wl_permits` | `permit_no`, `slot_id`, `pax`, `traveller_ids`, `channel`, `status` |
| `wl_group_requests` | `request_id`, `block_id`, `date`, `jeeps`, `start_time`, `status`, `decided_start_time` |
| `wl_refunds` | `refund_id`, `permit_no`, `reason`, `status`, `approved_by` |
| `cit_citizens` | `nic_no`, `name`, `phone`, `preferred_language` (seeded demo citizens) |

Migrations: one Alembic environment per service, each owning its own schema. Services never write to another service's schema.

---

## 6. Identity, consent and authorisation

### 6.1 Principals

| Principal | How it authenticates | Token |
|---|---|---|
| Partner agent (hotel) | OAuth2 client credentials with WSO2 (registered as an agent identity) | Agent token: `sub=<client_id>`, `cg_partner_id`, scopes |
| Guest / traveller | WSO2 login with a pre-seeded demo user | User token |
| Partner acting for a guest | Token exchange (RFC 8693): user token as `subject_token`, agent token as `actor_token` | On-behalf-of (OBO) token: `sub=<user>`, `act.sub=<agent client_id>`, scopes |
| Citizen | WSO2 login with NIC number and a one-time code sent by SMS (demo: fixed code). Anonymous use is allowed for questions only, not bookings | Citizen session; gov-portal-api calls the gateway with its service identity, `channel=citizen` and the citizen `user_ref` |
| Staff (officers, admins, auditors) | WSO2 login with official email, password and an authenticator code (MFA required) | Staff session with `role`, `department_id`, `office_id` claims |
| Partner portal user | WSO2 login (organisation users of the partner) | Partner portal session with `partner_id` and portal role (`owner`/`developer`/`finance`) |

### 6.2 Scopes

| Scope | Allows | Needs user (OBO) |
|---|---|---|
| `railways:read` | Search trains and availability | No |
| `railways:book` | Book and cancel seats | Yes |
| `wildlife:read` | Park and block status, slot availability | No |
| `wildlife:book` | Book and cancel permits | Yes |
| `immigration:eta.submit` | Submit ETA applications via A2A | Yes |
| `wildlife:group.request` | Submit group permit requests via A2A | Yes (organiser) |

### 6.3 WSO2 setup checklist

| # | Configure in WSO2 IS 7.3 | Notes |
|---|---|---|
| 1 | API resource `ceylongate-api` with the scopes above | |
| 2 | Agent identity / application for `cinnamon-life` with client credentials and token exchange grant enabled | Store `cg_partner_id` as a custom claim |
| 3 | Application for the hotel web UI (authorization code + PKCE) | Guests log in here |
| 4 | Demo users (3 German travellers, 1 local citizen) | Pre-seeded |
| 5 | Token exchange configured so the OBO token carries `act` | Verify with a script before writing gateway code |
| 6 | Short token lifetime (10 minutes) | |
| 7 | Citizen login flow: NIC as username plus SMS OTP (use a fixed OTP in demo) | |
| 8 | Staff login flow: email + password + TOTP; MFA enforced for the staff user store | |
| 9 | Partner organisation users for the partner portal | |
| 10 | Admin API access for the gateway so it can create, rotate and disable agent clients | Used by partner key management |
| 11 | Export the configuration into `infra/wso2/` with setup notes | Makes the setup repeatable |

Do this on day 1. If it is not working by the end of day 2, switch `AUTH_PROVIDER=local` and keep going. The rest of the system does not change.

### 6.4 Principal object

```python
class Principal(BaseModel):
    kind: Literal["partner_agent", "obo", "gov_service"]
    partner_id: str | None
    agent_client_id: str | None
    user_ref: str | None          # hashed; present for obo and citizen calls
    scopes: set[str]
    channel: Literal["partner", "citizen", "internal"]
    token_id: str                 # jti, for audit
```

### 6.5 Consent flow

The token proves who is acting and the broad scope. The CeylonGate consent record holds the specific limits.

| Step | Actor | Call | Result |
|---|---|---|---|
| 1 | Hotel agent | `POST /consents/requests` with purpose and items (train run, pax, date; slot, pax; ETA for named travellers) | `consent_request_id` and a consent URL |
| 2 | Guest | Opens the consent screen (hosted by the gateway, shown inside the hotel UI) and logs in with WSO2 | Sees each item in plain language, in their language |
| 3 | Guest | Approves | `consents` row created with scopes, limits and expiry (default 30 minutes) |
| 4 | Hotel agent | Token exchange with WSO2 to get an OBO token | OBO token |
| 5 | Hotel agent | Calls tools with `Authorization: Bearer <OBO>` and `X-CG-Consent: <consent_id>` | Gateway checks both |

The gateway MUST verify: the consent exists, is approved, not expired, not revoked; `consent.user_ref == principal.user_ref`; `consent.partner_id == principal.partner_id`; the requested action is within `consent.scopes` and `consent.limits` (same run or slot, pax not exceeded, amount not exceeded); and the consent has not been used up. On success the gateway updates `consents.used`.

### 6.6 Revocation

| Action | Effect |
|---|---|
| Admin revokes partner | `partners.status = revoked`, cache flag set, event `partner.revoked`, open consents for that partner are revoked, WSO2 application disabled through its admin API (or manually in the demo) |
| Next call from that partner | Refused at step 1 of the pipeline with `PARTNER_REVOKED` |

### 6.7 Staff authorisation

| Rule | Detail |
|---|---|
| Role check | Every gov-portal-api route declares the permission it needs (decorator `@requires("decide_eta_case")`). The check reads `role_permissions` |
| Department scope | Staff only see and act on records of their own department (and office, where the record has one), unless the permission's `scope_rule` is `all` |
| Menus | The web app asks `/me/permissions` and shows only allowed tools. Hiding a menu is never the only protection |
| Self-approval | A staff member can never approve their own policy change or their own partner application |
| Audit | Every staff action writes an audit row with `actor_type=officer`, staff ID and role |

### 6.8 Partner agent keys

| Rule | Detail |
|---|---|
| One key per agent | Each agent gets its own WSO2 client, created through the partner portal by an `owner` or `developer` |
| Subset of access | A key's scopes MUST be a subset of the partner's granted scopes |
| Environments | `sandbox` keys only reach sandbox data and are never billed; `production` keys reach live (here: demo) data and are billed |
| Secret shown once | The secret is returned once at creation and never stored by CeylonGate |
| Expiry and rotation | Keys expire (default 90 days). Rotation issues a new secret; the old one keeps working for 24 hours |
| IP allow-list | Optional. Calls from other addresses are refused with `IP_NOT_ALLOWED` |

---

## 7. Gateway

### 7.1 Public routes

| Route | Method | Purpose |
|---|---|---|
| `/mcp` | Streamable HTTP | MCP endpoint for partner agents |
| `/a2a/sovereign` | JSON-RPC (A2A) | Proxy to the sovereign agent |
| `/.well-known/agent-card.json` | GET | Sovereign agent card (served by the gateway, pointing to `/a2a/sovereign`) |
| `/consents/requests` | POST | Create a consent request |
| `/consents/requests/{id}` | GET | Consent screen data |
| `/consents/requests/{id}/approve` | POST | Guest approves (user token required) |
| `/consents/requests/{id}/deny` | POST | Guest denies |
| `/partners/applications` | POST | A company applies to become a partner |
| `/events` | GET (SSE) | Live events for the web app (filtered by role) |
| `/partner/credentials` | GET · POST | List and create agent keys (partner portal session) |
| `/partner/credentials/{id}/rotate` · `/revoke` | POST | Rotate or revoke a key |
| `/partner/webhook` | GET · PUT | Webhook URL and event subscriptions |
| `/partner/webhook/test` | POST | Send a signed test event |
| `/partner/usage` · `/partner/billing` · `/partner/tasks` | GET | Portal overview data |
| `/healthz` | GET | Health |

### 7.2 Internal routes (service token only)

| Route | Used by | Purpose |
|---|---|---|
| `/internal/state-changes` | gov-portal-api | Publish a confirmed officer state change to sandboxes |
| `/internal/partners/{id}/approve` · `/revoke` | gov-portal-api | Admin actions |
| `/internal/capacity` | gov-portal-api | Apply an approved capacity change |
| `/internal/citizen/tools/{tool}` | gov-portal-api | Same tools as MCP, with `channel=citizen` |
| `/internal/a2a/outbound` | sovereign-agent | Send a government query to a partner agent |
| `/internal/a2a/push` | sovereign-agent | Push a task update to a partner |
| `/internal/audit/verify` | gov-portal-api | Verify the hash chain |
| `/internal/services/{id}/enable` · `/disable` | gov-portal-api | Per-service on/off switch |
| `/internal/policies/reload` | gov-portal-api | Reload policy values after an approved change becomes effective |

### 7.3 Policy pipeline

Implemented as an ordered list of async steps in `pipeline/`. Every MCP tool call, A2A request and internal citizen call runs through it. Each step is a span.

| # | Step | Checks | Error code on failure |
|---|---|---|---|
| 1 | `authenticate` | Valid token, signature, issuer, expiry | `UNAUTHENTICATED` (401) |
| 2 | `partner_status` | Partner active; cache then database | `PARTNER_REVOKED` / `PARTNER_PENDING` (403) |
| 2a | `credential` | Key not revoked or expired; environment matches the target; caller IP in the key's allow-list | `KEY_REVOKED` / `KEY_EXPIRED` / `WRONG_ENVIRONMENT` / `IP_NOT_ALLOWED` (403) |
| 2b | `service_enabled` | The service is switched on in the catalogue | `SERVICE_PAUSED` (503) |
| 3 | `scope` | Token has the scope the action needs | `SCOPE_MISSING` (403) |
| 4 | `consent` | Section 6.5 checks, for actions that need a user | `CONSENT_REQUIRED` / `CONSENT_INVALID` / `CONSENT_EXCEEDED` (403) |
| 5 | `rate_limit` | Partner token bucket | `RATE_LIMITED` (429) |
| 6 | `identity_limit` | Per-traveller limits (section 7.5) | `IDENTITY_LIMIT` (409) |
| 7 | `quota` | Partner channel cannot take citizen quota (section 7.4) | `NO_PARTNER_AVAILABILITY` (409) |
| 8 | `idempotency` | `Idempotency-Key` header on booking actions | Returns the original result |
| 9 | `execute` | Call the sandbox or the sovereign agent | Upstream errors mapped to `UPSTREAM_ERROR` (502) |
| 10 | `audit` | Append to the audit log, success or failure | — |
| 11 | `meter` | Write `meter_events` per `fees.yaml` | — |
| 12 | `publish` | Publish the event | — |

Limits, quota ratios, consent lifetime and fees are read from `policy_values` (the version in effect now), not hard-coded. Steps 10 to 12 run for refused calls too (audit records the refusal, meter writes nothing, publish sends `call.refused`). Errors return `{ "error": { "code", "message", "trace_id" } }`. MCP tool errors return the same object as the tool's error content.

### 7.4 Citizen quota

| Rule | Detail |
|---|---|
| Reservation | `citizen_quota = ceil(capacity × CITIZEN_QUOTA_RATIO)` for every train run and park slot |
| Partner availability | `capacity − citizen_quota − booked_partner − max(0, booked_citizen − citizen_quota)` |
| Citizen availability | `capacity − booked_partner − booked_citizen` |
| Release | Within `QUOTA_RELEASE_HOURS` of departure, unused citizen quota becomes available to partners |
| Capacity increase | New capacity is split by the same ratio |

### 7.5 Limits

| Limit | Default |
|---|---|
| Partner rate limit | 60 requests per minute (per partner, configurable) |
| Seats per traveller per train run | 1 |
| Train bookings per traveller per day | 2 |
| Park permits per traveller per day | 2 |
| Consent lifetime | 30 minutes |

### 7.6 Fees (`fees.yaml`, seed values for `policy_values`)

```yaml
currency: LKR
partner:
  railways.search_trains: 1
  wildlife.get_park_status: 1
  wildlife.search_slots: 1
  railways.book_seats: 50
  wildlife.book_permit: 50
  immigration.eta_application: 50   # charged on completion only
  wildlife.group_permit_request: 200 # charged on completion only
  cancellations: 0
sandbox: 0                           # sandbox keys are never billed
citizen: 0                           # every citizen action, logged at zero
```

### 7.7 Audit hash chain

```
canonical = JSON of {seq, id, ts, actor_type, actor_id, on_behalf_of, action,
                     resource, outcome, details, trace_id}, keys sorted, no whitespace
row_hash  = SHA-256(prev_hash_hex + canonical)
genesis prev_hash = 64 zeros
```

- Appends MUST be serialised (single writer using `SELECT … FOR UPDATE` on the last row, or a Postgres advisory lock).
- `scripts/verify_audit.py` and `/internal/audit/verify` recompute the chain and report the first broken row.
- `details` MUST NOT contain names, passport numbers or document content.

### 7.8 Events

Published through the cache pub/sub and streamed by `/events` over SSE. Every event has `{type, ts, trace_id, data}`.

| Event | Emitted when |
|---|---|
| `state.changed` | A warden or supervisor change is published |
| `booking.created` / `booking.cancelled` | Bookings change |
| `consent.requested` / `consent.granted` / `consent.denied` | Consent lifecycle |
| `case.updated` | Any A2A case state change |
| `suggestion.created` / `suggestion.decided` | Supervisor queue |
| `partner.applied` / `partner.approved` / `partner.revoked` | Partner lifecycle |
| `meter.recorded` | A fee row is written |
| `call.refused` | The pipeline refused a call |
| `audit.appended` | Audit row added (the dashboard shows a counter, not contents) |
| `task.created` / `task.done` | Officer inbox changes |
| `policy.proposed` / `policy.approved` / `policy.effective` | Policy lifecycle |
| `service.paused` / `service.resumed` | Per-service switch |
| `credential.created` / `credential.revoked` | Partner key lifecycle |

### 7.9 Calls from the government to partners

| Purpose | How |
|---|---|
| A2A push notifications | The gateway POSTs task updates to the partner's registered push URL |
| Government queries (for example proof of accommodation) | The gateway sends an A2A `message/send` to the partner's Agent Card URL, skill `answer_government_query` |
| Signing | Every outbound request carries `X-CG-Signature`: a detached JWS (ES256) over the body using `GOV_SIGNING_KEY`. Partners verify with the public key published at `/.well-known/jwks.json` |
| Allow-list | Only URLs registered for the partner at onboarding are called |

---

## 8. Sandboxes (mock ministries)

A single FastAPI service with three routers. Internal only. Simple and deterministic. Returns realistic reference numbers.

### 8.1 Endpoints

| Router | Endpoint | Purpose |
|---|---|---|
| Railways | `GET /railways/trains?origin&destination&date` | Runs with partner and citizen availability |
| | `POST /railways/bookings` | Body: `run_id`, `class`, `travellers` (sandbox traveller IDs), `channel`. Returns `pnr` |
| | `DELETE /railways/bookings/{pnr}` | Cancel |
| | `POST /railways/runs/{run_id}/carriages` | Add a carriage (supervisor) |
| Wildlife | `GET /wildlife/parks/{park}/status` | Blocks with status and closure window |
| | `GET /wildlife/slots?block&date` | Slots with availability by channel |
| | `POST /wildlife/permits` · `DELETE /wildlife/permits/{no}` | Book and cancel |
| | `POST /wildlife/blocks/{block}/status` | Open or close a block (warden) |
| | `POST /wildlife/group-requests` · `PATCH /wildlife/group-requests/{id}` | Create and decide group permits |
| | `POST /wildlife/refunds` · `PATCH /wildlife/refunds/{id}` | Closure refunds |
| Immigration | `GET /immigration/travellers/{passport_no}` | Traveller record |
| | `GET /immigration/history/{passport_no}` | Previous visits |
| | `GET /immigration/watchlist/{passport_no}` | Watchlist check |
| | `POST /immigration/etas` | Issue an ETA (called by the sovereign agent after a decision) |

When a booking is requested for a closed block, or on a date inside a closure window, the sandbox returns `409 BLOCK_CLOSED`.

### 8.2 Seed data (`seed/`)

| Data | Content |
|---|---|
| Trains | Kandy → Ella: 4 runs per day (realistic names and times). Colombo Fort → Kandy for context. 14 days of runs from today. First class 60 seats, second class 120, observation 40 |
| Yala | Blocks 1 to 5, all open. Morning and afternoon slots, 20 jeeps per slot |
| Travellers | German family: two adults, one child. One adult has a previous visit recorded with a different name spelling (for example `Mueller` vs `Müller`), same passport number, compliant exit |
| Other travellers | 10 random travellers with clean records, one watchlist test record (not used in the main demo) |
| Background demand | Kandy–Ella runs in December pre-filled to around 80% so the supervisor suggestion can trigger with a few more bookings |
| Citizen | Profile for a family in Galle (NIC-based, Sinhala preference) |

`scripts/seed.py --reset` restores this state. Run it before every demo.

---

## 9. MCP tools (in the gateway)

Implemented with FastMCP (streamable HTTP), mounted at `/mcp`. Each tool is a thin function that builds a request, runs the pipeline (section 7.3), and returns a typed result. Tool descriptions are written for models: short, specific, with what each field means.

| Tool | Scope | Needs consent | Input | Output |
|---|---|---|---|---|
| `railways.search_trains` | `railways:read` | No | `origin`, `destination`, `date`, `pax`, `class?` | List of runs: `run_id`, times, class, `available_for_you` |
| `railways.book_seats` | `railways:book` | Yes | `run_id`, `class`, `travellers` (list of traveller tokens from consent), `idempotency_key` | `booking_id`, `pnr`, seats, fee |
| `railways.cancel_booking` | `railways:book` | Yes | `booking_id` | Status |
| `wildlife.get_park_status` | `wildlife:read` | No | `park` | Blocks with `status`, `closed_from`, `closed_to`, `reason` |
| `wildlife.search_slots` | `wildlife:read` | No | `park`, `date`, `pax`, `block?` | Slots with `available_for_you` |
| `wildlife.book_permit` | `wildlife:book` | Yes | `slot_id`, `pax`, `travellers`, `idempotency_key` | `permit_no`, fee |
| `wildlife.cancel_permit` | `wildlife:book` | Yes | `permit_no` | Status |

Rules:

- `available_for_you` is computed for the caller's channel. Partners never see citizen quota numbers.
- Traveller identity is never passed as a passport number in tool calls. At consent time each traveller gets a `traveller_token` bound to that consent. Tools accept tokens; the gateway resolves them to sandbox IDs.
- Every tool response includes `trace_id`.

---

## 10. Sovereign agent (A2A)

### 10.1 Agent Card

Served by the gateway at `/.well-known/agent-card.json` and pointing to `/a2a/sovereign`.

| Field | Value |
|---|---|
| `name` | `Sri Lanka Sovereign Government Agent` |
| `description` | Handles sensitive government services. Returns outcomes only. |
| `capabilities` | `streaming: true`, `pushNotifications: true` |
| `securitySchemes` | OAuth2 (WSO2), bearer |
| `skills` | `eta_application` |

Skill `eta_application`:

| Item | Detail |
|---|---|
| Input | DataPart: `travellers` (traveller tokens from consent), `arrival_date`, `departure_date`, `purpose` (`tourism`), `accommodation` (optional) |
| Output artifact | DataPart per traveller: `eta_no`, `status`, `valid_from`, `valid_until`, plus `outcome_jws` (signed) |
| Possible states | `submitted`, `working`, `input-required`, `completed`, `rejected` |

Skill `group_permit_request` (added in version 2):

| Item | Detail |
|---|---|
| Input | DataPart: `block`, `date`, `jeeps`, `preferred_start`, `organiser` (consent token) |
| Path | Always goes to the warden of that park (no auto-approval). The case brief suggests a start time to spread traffic |
| Output | Approved (with start time), counter-offer (different time or block, sent as `input-required` for the partner to accept), or rejected |

### 10.2 Case state machine

| From | Event | To | Who |
|---|---|---|---|
| — | Task received | `submitted` | Gateway proxy |
| `submitted` | Validation passes | `working` | Agent |
| `working` | Required information missing | `input_required` (A2A `input-required`) | Policy engine |
| `input_required` | Partner answers | `working` | Partner agent |
| `working` | No flags | `completed` | Policy engine (auto-approval) |
| `working` | One or more flags | `awaiting_officer` (A2A stays `working`, status message "with immigration officer") | Policy engine |
| `awaiting_officer` | Officer approves | `completed` | Immigration officer |
| `awaiting_officer` | Officer rejects | `rejected` | Immigration officer |
| `awaiting_officer` | Officer requests information | `input_required` | Immigration officer |

The task-level state is per application. Each traveller has their own decision inside it. The task completes when every traveller is decided.

### 10.3 Policy engine (deterministic)

Rules live in `policy/rules.yaml` and are evaluated in code. Models do not decide outcomes.

| Rule ID | Condition | Result |
|---|---|---|
| `R1_PASSPORT_VALIDITY` | Passport expires less than 6 months after arrival | Flag |
| `R2_NAME_MISMATCH` | Name differs from a previous visit record for the same passport number | Flag |
| `R3_PRIOR_OVERSTAY` | Any previous visit with `compliant=false` | Flag |
| `R4_WATCHLIST` | Passport on the watchlist | Flag, high severity |
| `R5_ACCOMMODATION` | No accommodation information for the first night | Ask partner (`input_required`) |
| `R6_STAY_LENGTH` | Stay longer than 30 days | Flag |

Auto-approve only when no flags remain. Each flag stores `rule_id`, `severity`, and `evidence` (non-PII description such as "name spelling differs from record dated 2024-03-11").

### 10.4 Asking the partner (agent to agent)

| Step | Behaviour |
|---|---|
| 1 | Policy engine finds `R5_ACCOMMODATION` unmet |
| 2 | Agent creates a `pending_queries` row and moves the task to `input-required` with a DataPart: `{ "request": "proof_of_accommodation", "fields": ["property_name", "booking_ref", "check_in", "check_out", "guest_count"] }` |
| 3 | The partner agent receives the state change (stream or push), recognises the structured request, answers from its own booking system, and sends `message/send` on the same task with the answer DataPart |
| 4 | The agent records the answer, re-runs the policy, and continues |

The partner MUST be able to answer structured requests without asking the guest when it has the data. If it does not have the data, it asks the guest and replies later.

### 10.5 Case brief (AI)

Generated with structured output when a case reaches `awaiting_officer`. Uses `get_model("SOVEREIGN")`.

```python
class CaseBrief(BaseModel):
    summary: str                       # 2-3 plain sentences
    flags: list[FlagExplanation]       # rule_id, what was found, why it matters
    evidence_checked: list[str]        # what records were compared
    recommendation: Literal["approve", "reject", "request_info"]
    reasoning: str                     # short, cites rule IDs
    suggested_question: str | None     # if request_info
    confidence: Literal["low", "medium", "high"]
```

The brief is advice. The officer's decision is stored separately, with `override = (decision != recommendation)`.

### 10.6 Signed outcomes

`signing.py` produces a compact JWS (ES256) over `{eta_no, status, valid_from, valid_until, traveller_ref, case_id, issued_at}`. The partner verifies with `/.well-known/jwks.json`. Optional stretch: also issue it as a verifiable credential through WSO2 (OID4VCI).

### 10.7 Implementation notes

- Use ADK for the agent and expose it with the ADK A2A utilities, or implement the A2A request handler with `a2a-sdk` and call ADK internally. Either way, the policy engine and case store are plain Python, called as tools or before the model runs.
- The model's tools: `get_traveller_summary`, `get_visit_history`, `check_watchlist`, `evaluate_policy`, `ask_partner`. Keep it to these five.
- Every state change writes `case_events`, emits `case.updated`, appends to audit and creates a span.
- Push updates go through the gateway (`/internal/a2a/push`). The sovereign agent never calls partners directly.

---

## 11. Gov portal API (officers, admin, citizen)

### 11.1 Admin: partner onboarding

| Endpoint | Behaviour |
|---|---|
| `GET /admin/applications` | Pending applications, each with an AI summary (requested scopes, risk notes, suggested rate limit) |
| `POST /admin/applications/{id}/approve` | Body: granted scopes, rate limit. Creates or activates the partner and WSO2 client |
| `POST /admin/applications/{id}/reject` | With a reason |
| `POST /admin/partners/{id}/revoke` · `/reinstate` | Calls the gateway internal route |

### 11.2 Command Box (wardens)

```python
class StateChange(BaseModel):
    service: Literal["wildlife", "railways"]
    action: Literal["close_block", "open_block", "cancel_run", "restore_run"]
    target: str                        # e.g. "yala/block-1"
    from_date: date
    to_date: date | None
    reason: str
    interpretation: str                # plain sentence shown to the officer
```

| Step | Behaviour |
|---|---|
| 1 | Officer types text in Sinhala, Tamil or English |
| 2 | `get_model("OFFICER")` returns one or more `StateChange` objects using structured output |
| 3 | UI shows each change with its `interpretation` and editable fields |
| 4 | Officer confirms. Only then is the change sent to `/internal/state-changes` |
| 5 | Sandbox updates, event `state.changed` fires, audit records the officer and the original text |

If parsing fails or is ambiguous, the UI shows "I could not understand this. Please rephrase." Nothing is published without confirmation.

### 11.3 Workbench (immigration officers)

| Endpoint | Behaviour |
|---|---|
| `GET /workbench/cases?state=awaiting_officer` | Queue with SLA time remaining |
| `GET /workbench/cases/{id}` | Case, brief, flags, timeline, `trace_id` |
| `POST /workbench/cases/{id}/decision` | Body: `decision`, `note`, per traveller. Writes decision and override, signals the sovereign agent to continue |
| `POST /workbench/cases/{id}/request-info` | Body: question. Moves the case to `input_required` |

### 11.4 Supervisor (railways)

| Behaviour | Detail |
|---|---|
| Demand job | Every 30 seconds, compute load factor per run for the next 14 days |
| Trigger | Load factor ≥ 0.85 and at least one carriage available in the depot (seeded) creates a suggestion (once per run) |
| Suggestion text | `get_model("OFFICER")` writes a short explanation from the numbers |
| Decision | `POST /supervisor/suggestions/{id}/approve` calls `/internal/capacity`; capacity is split by the citizen quota ratio |

### 11.5 Auditor

| Endpoint | Behaviour |
|---|---|
| `GET /auditor/overrides` | Cases where the officer decision differs from the AI recommendation |
| `GET /auditor/verify` | Hash chain status |
| `GET /auditor/consents` | Consent log (partner, scopes, purpose, time; hashed user refs) |

### 11.6 Citizen assistant

| Step | Component | Detail |
|---|---|---|
| 1 | Browser | Records audio (WebM/Opus) with `MediaRecorder`. Typed input is always available as a fallback |
| 2 | `POST /citizen/turn` | Receives audio or text plus language preference |
| 3 | Speech-to-text | Cloud Speech-to-Text v2 (`si-LK` with the chirp model; Tamil with Chirp 3). Audio is processed in memory and not stored |
| 4 | Planner | ADK agent with `get_model("CITIZEN")`. Tools: `search_trains`, `get_park_status`, `search_slots`, `book_seats`, `book_permit`, each calling `/internal/citizen/tools/*` with `channel=citizen` |
| 5 | Confirmation | Before booking, the assistant reads back the plan and asks for a yes. The UI shows a large confirm button |
| 6 | Response | Short text in the user's language, plus audio from Gemini-TTS |
| 7 | Session | Conversation state kept in memory per session (ADK session service), cleared after 30 minutes |

Plain-language rules for the citizen prompt: one step at a time, no technical words, numbers and times stated clearly, always say when something changed (for example "Block 1 is closed, so I chose Block 5").

### 11.7 Sign-in

| Endpoint / page | Behaviour |
|---|---|
| `/login` (web) | One page with three tabs: Citizen, Government staff, Partner business. Each starts the matching WSO2 flow |
| `GET /me` | Returns the signed-in principal with role, department and permissions |
| `GET /me/permissions` | Used by the web app to build menus |

### 11.8 Officer home ("My work")

| Endpoint | Behaviour |
|---|---|
| `GET /tasks?mine=true` | Open tasks for the signed-in staff member's role, department and office, oldest due first |
| `POST /tasks/{id}/done` | Marks done; most tasks are completed by acting on them in their own tool |
| `GET /home/summary` | Counts for the header row (open tasks, permits today, active closures) and admin notices |

Task sources: flagged ETA cases, group permit requests, closure refunds (created when a permit holder declines the offered alternative), closure end reminders (created when a closure is published), capacity suggestions, and policy approvals.

### 11.9 Staff and roles administration

| Endpoint | Behaviour |
|---|---|
| `GET /admin/staff` | Staff list with filters (department, search) |
| `POST /admin/staff` | Invite: creates the WSO2 user and sends an invitation; status `invited` until MFA is set up |
| `PATCH /admin/staff/{id}` | Change role, office, or suspend |
| `GET /admin/roles` | Role and permission table |

Permission table (seed for `role_permissions`):

| Permission | Warden | Immigration officer | Railways supervisor | Dept admin | Platform admin | Auditor |
|---|---|---|---|---|---|---|
| `publish_field_update` | yes | — | yes | — | — | — |
| `decide_case` | permits | ETA | — | — | — | — |
| `approve_capacity` | — | — | yes | — | — | — |
| `manage_staff` | — | — | — | own dept | all | — |
| `propose_policy_change` | — | — | — | own dept | all | — |
| `approve_policy_change` | — | — | — | — | all (not own) | — |
| `manage_partners` | — | — | — | — | yes | — |
| `read_audit` | own actions | own actions | own actions | dept | — | all |

### 11.10 Services and policies

| Endpoint | Behaviour |
|---|---|
| `GET /admin/services` | Service catalogue with exposure, human-decision rule, fees and on/off state |
| `POST /admin/services/{id}/disable` · `/enable` | Per-service switch with a required reason; calls the gateway; audited |
| `GET /admin/policies` | Current values, scheduled values and ETA rules |
| `POST /admin/policies/changes` | Propose a change: key, new value, effective date, reason |
| `POST /admin/policies/changes/{id}/approve` · `/send-back` | Second person decides; refused if the approver proposed it |

A scheduled job applies approved changes at `effective_from`, writes `policy.effective`, and calls `/internal/policies/reload`. ETA rule thresholds live in `policy_values` too, so the policy engine reads them at run time.

### 11.11 Citizen account

| Endpoint | Behaviour |
|---|---|
| `GET /citizen/bookings` | Upcoming and past bookings with QR payloads |
| `POST /citizen/bookings/{id}/cancel` | Cancel through the gateway (`channel=citizen`) |
| `GET /citizen/data-log` | "Who used your data": audit rows where `on_behalf_of` is this citizen, shown in plain language |
| `GET /citizen/consents` · `POST /citizen/consents/{id}/withdraw` | Consents given to partners, with withdrawal |

---

## 12. Hotel partner (outside government)

This represents any private partner. It must only use what the gateway exposes.

### 12.1 Hotel agent behaviour

| Behaviour | Implementation |
|---|---|
| Plans from a goal | ADK agent on `PARTNER_MODEL`. Tools: `rooms.check_and_hold`, MCP tools from the gateway (via ADK MCP toolset), `gov.submit_eta` (A2A client), `consent.request` |
| Reads live state first | The prompt requires `wildlife.get_park_status` and `railways.search_trains` before proposing a plan |
| Adapts | If a block is closed or a train is full, choose the best alternative and explain the change in one sentence |
| One consent | Collects all government items into one consent request after the guest agrees to the plan |
| Books | After consent: book rooms (own system), seats and permit (MCP), submit ETA (A2A) |
| Answers government queries | A2A server skill `answer_government_query` answers structured requests from its own booking records |
| Tracks delegated tasks | Receives pushes at `/webhooks/ceylongate` (verifies the JWS signature) and updates the guest view |

### 12.2 Hotel Agent Card

| Field | Value |
|---|---|
| `name` | `Cinnamon Life Concierge (demo)` |
| `skills` | `answer_government_query`: input is a structured request, output is a structured answer |
| `securitySchemes` | Accepts gateway-signed requests only |

### 12.3 Hotel web UI

| Area | Content |
|---|---|
| Chat | Guest conversation with the concierge |
| Plan card | Itinerary with each item labelled by source (hotel, Railways, Wildlife, Immigration) |
| Consent screen | Embedded gateway consent page with each item in plain words |
| Status | ETA status per traveller, live from pushes ("with immigration officer", "approved") |
| Badge | "Demo partner. Ministry systems are sandboxed." |

---

## 13. Web app

One React web app, desktop first and responsive down to tablet and phone widths. There is no native mobile app. Every screen is drawn in the **CeylonGate Government UI** canvas; build to it.

| Portal | Route | Who | Main content |
|---|---|---|---|
| Sign-in | `/login` | Everyone | Three tabs (citizen, staff, partner), language switch, links to apply as a partner |
| Citizen | `/citizen` | Citizens | Conversation with voice and typed input, plan panel with changes highlighted, confirm, read aloud, language and text-size controls |
| | `/citizen/bookings` | Citizens | Tickets with QR, cancel, print, updates, "who used your data", consents |
| Officer | `/staff` | All staff | "My work": task inbox, counts, park or office status, team on duty, admin notices |
| | `/staff/command` | Wardens, railways supervisors | Command Box with interpretation, editable fields, effect preview, confirm |
| | `/staff/workbench` | Immigration officers, wardens (permits) | Case queue, case timeline, AI brief, record, decision |
| | `/staff/capacity` | Railways supervisors | Load chart, suggestions, approve or decline |
| Administration | `/admin/partners` | Platform admin | Applications with AI summary, access to grant, partner list with on/off |
| | `/admin/staff` | Platform and dept admins | Staff list, role table, invite |
| | `/admin/policies` | Platform and dept admins | Changes waiting for approval, service catalogue with switches, platform rules, ETA rules, history |
| | `/admin/oversight` | Auditor, leadership | Revenue, traffic split, overrides, audit chain, live A2A tasks, consent log, refused calls, trace links |
| Partner portal | `/partner` | Partner users | Usage, services, delegated tasks, billing |
| | `/partner/keys` | Partner owners and developers | Agent keys, environments, create (secret once), rotate, revoke, IP allow-list, webhook, agent card, test event, key activity |
| Consent | `/consent/{request_id}` | Travellers and citizens | Government-hosted page shown inside partner sites; plain-language items, what is shared, allow or decline |

| Requirement | Detail |
|---|---|
| Look | Fluid Systems base (porcelain `#fbfcfb`, sage `#2a6b4f`, hairline dividers, radius 0, no shadows; Poppins, Inter, JetBrains Mono) with a maroon `#7b1a2e` and gold `#c8931e` identity strip and a trilingual government header. Amber `#a35824` only for problems |
| Fonts | Noto Sans Sinhala and Noto Sans Tamil for local text |
| Live updates | One `useEvents()` hook on `/events` (SSE), feeding TanStack Query cache updates |
| Languages | Sinhala, Tamil and English for citizen and staff portals (i18n JSON files); partner portal and consent page also German as a demo |
| Menus by role | Built from `/me/permissions` |
| Accessibility | Real buttons and labels, 44 px targets, 4.5:1 contrast, keyboard use, larger-text control on citizen pages |
| Trace links | Every case, consent and booking links to its trace (Jaeger locally, Cloud Trace in the cloud) |
| Honesty banner | Footer on every page: "Prototype. Ministry systems are sandboxed." |

---

## 14. Observability (OpenTelemetry)

### 14.1 Setup

`cg_common/telemetry.py` exposes `setup_telemetry(service_name, app=None)` and is called first in every service.

| Item | Detail |
|---|---|
| Traces | `TracerProvider` with OTLP gRPC exporter to `OTEL_EXPORTER_OTLP_ENDPOINT` |
| Logs | Standard logging bridged to OTel; JSON format with `trace_id` and `span_id` |
| Metrics | Counters and histograms listed in 14.4 |
| Auto-instrumentation | FastAPI, httpx, SQLAlchemy/asyncpg, redis |
| ADK | ADK emits spans through the OTel API; they join the active trace |
| Frontend | `@opentelemetry/sdk-trace-web` with fetch instrumentation; propagates `traceparent` to the APIs |
| Collector | `infra/otel-collector.yaml` exports to Jaeger locally; `otel-collector.gcp.yaml` exports to Cloud Trace and Cloud Logging |

### 14.2 Context propagation

| Hop | Rule |
|---|---|
| Browser → APIs | `traceparent` header |
| Hotel agent → gateway (MCP and A2A) | `traceparent` header on every HTTP request |
| Gateway → sandboxes, sovereign agent, partners | `traceparent` header |
| Asynchronous waits (officer decisions, partner answers) | Store `trace_id` on the case; new spans for later steps link to the original span (span links) so the timeline stays connected |
| Database rows | `trace_id` on audit, meter, case and case event rows |

### 14.3 Span attributes

| Attribute | Meaning |
|---|---|
| `cg.partner_id` | Partner organisation |
| `cg.channel` | `partner` / `citizen` / `internal` |
| `cg.user_ref` | Hashed user reference |
| `cg.consent_id` | Consent used |
| `cg.case_id`, `cg.a2a_task_id`, `cg.a2a_state` | Delegated task details |
| `cg.pipeline.step`, `cg.refusal_code` | Pipeline step and refusal reason |
| `cg.decision`, `cg.override` | Officer decision and whether it differs from the AI |
| `cg.fee_lkr` | Fee recorded |
| `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` | Model used and token counts |

`OTEL_CAPTURE_CONTENT=false` is the default and MUST stay false outside local debugging. Government-side prompts and responses are never exported.

### 14.4 Metrics

| Metric | Type | Labels |
|---|---|---|
| `cg_calls_total` | Counter | `tool`, `channel`, `outcome` |
| `cg_refusals_total` | Counter | `code` |
| `cg_fees_lkr_total` | Counter | `partner_id`, `service` |
| `cg_case_duration_seconds` | Histogram | `skill`, `path` (`auto` / `officer`) |
| `cg_officer_wait_seconds` | Histogram | `role` |
| `cg_model_latency_seconds` | Histogram | `role`, `model` |
| `cg_overrides_total` | Counter | `skill` |

---

## 15. Google services used

| Product | Where | Notes |
|---|---|---|
| Gemini API (`gemini-3.8-flash`) | Hotel agent; government roles during development | |
| Gemma 4 | Government roles for the sovereign demo | Via Gemini API first, then self-hosted on Cloud Run GPU with vLLM |
| Agent Development Kit | All agents | |
| A2A and MCP | Delegated tasks and direct tools | |
| Cloud Speech-to-Text v2 | Citizen voice | `si-LK` (chirp), Tamil (Chirp 3) |
| Gemini-TTS | Citizen voice output | Sinhala in preview |
| Cloud Run | All services in the cloud deployment | |
| Cloud Run with GPU | Self-hosted Gemma | Max instances 1, scale to zero |
| Cloud SQL (PostgreSQL) | Database in the cloud | |
| Memorystore (Valkey) | Cache in the cloud, when switching | Same client, change `CACHE_URL` |
| Firebase Hosting | Web app | |
| Cloud Trace and Cloud Logging | Observability in the cloud | Through the OTel Collector |
| Secret Manager, Artifact Registry, Cloud Build | Deployment | |
| Google AI Studio | Prompt testing and Gemma checks | |

---

## 16. Local development

### 16.1 Docker Compose

`infra/docker-compose.yml` runs: `postgres`, `redis`, `wso2-is`, `otel-collector`, `jaeger`, `sandboxes`, `gateway`, `sovereign-agent`, `gov-portal-api`, `hotel-agent`, `web`.

| Command | Purpose |
|---|---|
| `make up` | Start everything |
| `make seed` | Reset and seed data |
| `make scenario` | Run `scripts/run_scenario.py` |
| `make test` | All unit and contract tests |
| `make evals ROLE=SOVEREIGN` | Model evals for one role |
| `make verify-audit` | Check the audit chain |
| `make tokens` | Print local dev tokens (when `AUTH_PROVIDER=local`) |

### 16.2 Developer notes

- WSO2 IS needs about 2 GB of memory. Developers without enough memory run `AUTH_PROVIDER=local`.
- Each service has a `README.md` with its routes, env vars and how to run it alone.
- Hot reload with `uvicorn --reload` and Vite.

---

## 17. Cloud deployment

| Component | Target | Notes |
|---|---|---|
| Python services | Cloud Run, one service each | Gateway and hotel agent public; others internal ingress with service-to-service auth |
| WSO2 IS | Cloud Run (container) or a small Compute Engine VM | A VM is simpler if startup time is a problem |
| Gemma | Cloud Run with GPU, vLLM container | Request GPU quota early; use the E4B size if the larger model does not fit |
| Database | Cloud SQL for PostgreSQL | |
| Cache | Redis on Memorystore, or Memorystore for Valkey | |
| Web | Firebase Hosting | |
| Collector | Cloud Run sidecar or a separate service using `otel-collector.gcp.yaml` | |
| Secrets | Secret Manager mounted as env vars | `GOOGLE_API_KEY`, `GOV_SIGNING_KEY`, `PII_HASH_KEY`, `INTERNAL_SERVICE_TOKEN` |

Deploy scripts live in `infra/cloudrun/`, one per service, using images from Artifact Registry built by Cloud Build.

---

## 18. Testing and evaluation

### 18.1 Unit tests (must exist)

| Area | Tests |
|---|---|
| Pipeline | Each refusal code; order of steps; refused calls still audited |
| Consent | Wrong user, wrong partner, expired, exceeded pax, exceeded amount, reused |
| Quota | Partner cannot take citizen seats; release window; capacity increase split |
| Audit | Chain builds; tampering one row is detected at that row |
| Policy engine | Each rule with positive and negative cases; auto-approve only with no flags |
| Case state machine | Every allowed transition; disallowed transitions raise errors |
| Signing | Outcome JWS verifies with the published key; tampered payload fails |
| Staff permissions | Each role can only call its allowed routes; department scope enforced; menus match `/me/permissions` |
| Two-person rule | Proposer cannot approve; approved values apply only from their effective date |
| Partner keys | Key scopes must be a subset of granted scopes; revoked, expired, wrong-environment and wrong-IP calls refused; sandbox calls never billed |

### 18.2 Contract tests

| Contract | Check |
|---|---|
| MCP | Tool list and input schemas match section 9; an MCP client can call each tool |
| A2A | Agent Card valid; `message/send` creates a task; `input-required` round trip works; push received and signature verifies |
| Events | Every event type in 7.8 has the required fields |

### 18.3 Scenario test (`scripts/run_scenario.py`)

Runs the full story without the browser and asserts each result. This is the main regression test.

| Step | Assertion |
|---|---|
| 1. Admin approves Cinnamon Life | Partner `active`, scopes granted |
| 2. Warden closes Block 1 | Block 1 `closed` for 3 days; `state.changed` emitted |
| 3. Hotel agent plans the package | Plan avoids Block 1; uses Block 5 |
| 4. Consent requested and approved | Consent row with correct limits |
| 5. Train and permit booked | Bookings exist; fees recorded; citizen quota untouched |
| 6. ETA submitted | 2 travellers auto-approved; 1 `awaiting_officer` |
| 7. Proof of accommodation | Task went through `input-required` and back to `working` without guest input |
| 8. Officer approves | Case `completed`; signed outcome verifies; override recorded correctly; ETA fee recorded |
| 9. Citizen books the same train and park | Uses citizen quota; fee 0; moved to Block 5 |
| 10. Supervisor approves carriage | Capacity increased; split by quota ratio |
| 11. Admin revokes a test partner | Next call returns `PARTNER_REVOKED` |
| 12. Audit verify | Chain intact |
| 13. Partner creates a second agent key with read-only access | Key works for `railways.search_trains`; booking refused with `SCOPE_MISSING` |
| 14. Group permit request | Task appears in the warden's inbox; warden counter-offers 06:30; partner accepts; permit issued; LKR 200 recorded on completion |
| 15. Policy change | Dept admin proposes Yala quota 35%; same person cannot approve; platform admin approves; value applies at its effective date |
| 16. Service switch | Disabling Wildlife returns `SERVICE_PAUSED` for partners and citizens; enabling restores it |
| 17. Citizen data log | Citizen sees the railways and wildlife actions taken for them, and no partner consents |

### 18.4 Model evals (`evals/`)

| Role | Cases | Pass criteria |
|---|---|---|
| OFFICER (Command Box) | 25 texts in English, Sinhala and Tamil | Correct action, target and dates in ≥ 90% |
| SOVEREIGN (case brief) | 15 flagged cases | Valid schema 100%; recommendation matches expected in ≥ 85%; cites the right rule IDs |
| CITIZEN (planner) | 15 requests | Correct tools called; asks for confirmation before booking in 100% |
| PARTNER (hotel planner) | 10 trip requests including closures | Never books a closed block; reads status before planning in 100% |

`run_evals.py --role X` prints a table per model. Run it on Gemini and on Gemma before switching, and keep the results in `evals/results/` for the README.

---

## 19. Milestones (27 Nov to 10 Dec)

| Dates | Milestone | Acceptance |
|---|---|---|
| 27 Nov | Migration inventory, `cg_common`, OTel in all existing services, Compose with Postgres, Redis, Collector, Jaeger | Traces from every service visible in Jaeger |
| 28 Nov | Sandboxes reorganised and seeded; WSO2 IS running with the partner agent identity, citizen OTP login, staff MFA login and demo users; sign-in page | `make seed` works; OBO token obtained by script; all three sign-ins work |
| 29 Nov – 1 Dec | Gateway pipeline, consent API, MCP tools, audit chain, metering, quota, revocation | Scenario steps 1, 4, 5, 11, 12 pass |
| 2 – 3 Dec | Sovereign agent: A2A server, policy engine, case store, `input-required` round trip, push via gateway, signed outcomes | Scenario steps 6, 7 pass |
| 4 Dec | Workbench API and UI; case brief | Scenario step 8 passes |
| 5 Dec | **Team lock.** Hotel agent planner with replan; Command Box with confirm | Scenario steps 2, 3 pass |
| 6 Dec | Citizen voice pipeline; supervisor suggestions | Scenario steps 9, 10 pass |
| 7 Dec | Oversight dashboard; partner admin; staff and roles; services and policies with two-person approval; partner keys page; officer home; i18n; evals on Gemini and Gemma | Scenario steps 1–17 pass; eval tables saved |
| 8 Dec | Cloud deployment; Gemma on Cloud Run GPU; collector to Cloud Trace | Scenario passes against the cloud deployment |
| 9 Dec | Demo video, README, architecture diagram, responsible AI section | Video ≤ 3 minutes |
| 10 Dec | Buffer; submit before 11:59 PM | Submitted |

---

## 20. Demo script outline

| Time | View | Action |
|---|---|---|
| 0:00 – 0:15 | Title | One line: government services as a safe platform for every sector |
| 0:15 – 0:30 | `/admin/partners` | Approve Cinnamon Life with three scopes |
| 0:30 – 0:45 | `/staff/command` | Warden types the Block 1 closure, sees the interpretation, confirms |
| 0:45 – 1:30 | `/hotel` | Guest asks for the 5-day trip; plan avoids Block 1; one consent; bookings made; ETA submitted; status shows one traveller with an officer; proof of accommodation answered agent to agent |
| 1:30 – 1:55 | `/staff/workbench` | Officer reads the brief and approves; hotel view updates live |
| 1:55 – 2:25 | `/citizen` | Sinhala voice request; local quota seats; Block 5; zero fee; answer read aloud |
| 2:25 – 2:40 | `/staff/capacity` | Approve an extra carriage |
| 2:40 – 3:00 | `/admin/oversight` | Revenue, traffic split, override, consent log, open one trace across all hops, revoke a test partner |

Detailed narration goes in `docs/demo-script.md`.

---

## 21. Conventions and definition of done

### 21.1 Code conventions

| Topic | Rule |
|---|---|
| Types | Pydantic models for every request, response, tool input, event and model output |
| Errors | Use the error codes in 7.3; never return raw exceptions |
| Time | UTC in storage; Asia/Colombo for display |
| IDs | Prefixed IDs from `cg_common/ids.py` |
| Secrets | Only from env or Secret Manager; never committed |
| PII | Only sandboxes hold raw identifiers; everywhere else uses `user_ref` or traveller tokens |
| Prompts | In `prompts/` files, versioned, one per role |
| Logging | Structured JSON with `trace_id`; no PII |
| Commits | Small, one concern each, with the service name as prefix (`gateway: add quota step`) |

### 21.2 Definition of done (per feature)

- Behaviour matches the Concept document and this guide.
- Unit tests and, where relevant, contract tests pass.
- Spans and audit rows appear for the feature.
- No PII in logs, spans or gateway tables.
- The scenario script still passes.
- The service README is updated.

---

## 22. Risks and fallbacks

| Risk | Fallback |
|---|---|
| WSO2 setup delays | `AUTH_PROVIDER=local` with identical claims; return to WSO2 when stable |
| Gemma tool-calling or schema errors | Keep decisions in the policy engine; reduce tools; retry with validation errors; use Gemma through Gemini API if self-hosting fails |
| GPU quota or cost | Request quota on day 1; use a smaller Gemma 4 size; record the demo segment on self-hosted Gemma and run the rest on the Gemini API path |
| Sinhala speech accuracy | Test with real recordings on day 1; typed input always visible |
| A2A library changes | Pin versions in `pyproject.toml`; contract tests catch breakage |
| SSE drops on Cloud Run | Client reconnects with `Last-Event-ID`; the gateway replays the last 100 events from the cache |
| Demo-day data drift | `make seed` before every run; the scenario script is the rehearsal |

---

## 23. Open decisions (record in `docs/decisions.md`)

| Decision | Default until decided |
|---|---|
| Expose the sovereign agent through ADK A2A utilities or a custom `a2a-sdk` handler | ADK utilities, if push notifications and `input-required` work with them |
| WSO2 IS on Cloud Run or on a VM | VM if cold start exceeds 60 seconds |
| Issue ETAs as verifiable credentials | Stretch goal after 7 Dec |
| Gemma size for the sovereign demo | 26B A4B if it fits the GPU; otherwise E4B |
