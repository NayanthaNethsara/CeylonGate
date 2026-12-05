# Architecture review

Review of the whole repository as of December 2026: what is solid, what was cleaned up, and what to change before CeylonGate runs as a real product. How the system works today is in [architecture.md](architecture.md).

## Summary

The core design is sound and worth keeping: one governed front door, a declarative policy pipeline, consent with sealed traveller tokens, a citizen reserve on every quota, rules that decide and AI that only advises, two-person policy approval, and a hash-chained audit log with signed exports. Layering inside each service (routers, services, repositories, models) is consistent, and the suite of 129 in-process system tests is a strong base.

The main gaps are operational rather than conceptual: no migrations, no CI, background jobs that are not safe with more than one replica, writes that span several commits and services without reconciliation, one shared internal token that is trusted for the acting identity, and AI calls sitting on the critical path of workflows that rules already decide.

## What changed in this pass

| Change | Why |
|---|---|
| **Fixed: idempotent retries.** The idempotency lookup now runs after the access checks and before consent, limits and quota | A partner retrying a booking with the same `Idempotency-Key` was refused with `CONSENT_EXCEEDED` (consent item already used) and never got the stored result. New test `test_retried_booking_with_same_idempotency_key_returns_first_result` |
| **Fixed: double confirm.** `pop_pending_action` locks the row (`SELECT ... FOR UPDATE`) | Two concurrent Confirm clicks could both execute the same citizen booking |
| **Fixed: orphaned group requests.** The sovereign agent writes the AI brief before creating the sandbox group request | A model failure left a pending group request in the wildlife system with no case |
| **Added: production guard.** `APP_ENV=production` refuses to start with local auth, default secrets, no signing key or staff MFA off | `AUTH_PROVIDER` defaults to `local`, which lets anyone mint staff tokens through demo sign-in |
| **Changed: demo seeding only in development.** Gateway and portal seed an empty database only when `APP_ENV=development` | A fresh production database was filled with demo staff, partners and keys |
| **Refactored: gateway A2A.** `open_task` and `relay_to_route` in `services/a2a_routing.py`; internal A2A routes moved to `routers/internal/a2a.py` | The partner and citizen paths duplicated forwarding, routing and syncing; `a2a_proxy.py` went from 387 to 160 lines and only holds public routes |
| **Refactored: sandboxes.** `railways_ops.py` split into `schemas/railways.py` and `services/railways.py`; MCP servers moved to `mcp_servers/`; railway constants moved out of `seed.py` | Railways now matches the wildlife layout, and business logic no longer imports the seed module |
| **Removed dead code** | `cg_portal/citizen_agent.py` (re-export shim), the in-memory `_conversations` path in the citizen runtime (kept only for an old test, now rewritten against the database), unused `prompts/citizen.md`, unused Cinnamon `ui/item.tsx`, untracked `archive/` bytecode |
| **Fixed: `scripts/dev_tokens.py`** | Its staff tokens had no `azp`, `email_verified` or MFA claim, so the portal refused every one |
| **Docs rewritten** | Root README linked five deleted documents and described SQLite and rule fallbacks that no longer exist; service READMEs referenced deleted decision records |

All 129 tests pass, ruff is clean, both web apps build.

## Recommendations

Priorities: **P0** before any real deployment, **P1** before scaling or onboarding real partners, **P2** quality and maintainability.

### P0: security and correctness

**1. Make policy changes enforceable only through the two-person flow.**
Policy lives in four stores (`portal.policy_values`, `gw.policy_values`, `sov.rule_values`, `sbx.quota_settings`) and is pushed by the portal. The gateway's `PUT /internal/policies` and the sovereign agent's `PUT /internal/rules` accept any value from any holder of the internal token, which bypasses two-person approval, and a failed push at start-up is only logged, so stores can drift silently.
*Recommendation:* keep the portal as the only writer. Push a versioned snapshot (`version`, `change_id`, values) and have each enforcer reject anything older than what it holds and audit what it applied. Re-push from the existing 60-second policy job whenever an enforcer reports an older version. This keeps today's shape and closes both holes.
*Done: only the portal's token may push; pushes are versioned snapshots that enforcers apply only when newer (older ones get `CONFLICT`); the gateway audits `policy.applied`; the policy job re-pushes every minute. `tests/portal/test_policy_push.py` covers it.*

**2. Stop trusting body-supplied identity on internal routes.**
Every internal call uses one shared `X-Internal-Token`, and internal routes take the actor from the request body (`officer_id`, `decided_by`, `user_ref`, `nic`). Anyone holding the token can act as any officer or citizen, and the audit chain records whatever they claim.
*Recommendation:* the portal signs a short-lived "acting as" JWT (ES256, the key already exists) with staff ID, role, department or citizen ref, and the gateway and sovereign agent verify it and take the actor from it. Also give each service its own internal token so a compromised service cannot call routes it never needs.
*Done: each service has its own token and every internal route names its allowed callers; the portal signs `X-Acting-Identity` with its own key and write routes take the officer or citizen from it. `tests/gateway/test_internal_identity.py` covers wrong callers and forged, expired or missing identities. Scoping secrets per container is left to the pilot deployment.*

**3. Keep government secrets out of the partner container.** *Done: the hotel agent has its own settings, `.env.hotel`, errors, auth and AI client, depends on no government package, and its image holds no government source. `tests/hotel/test_partner_boundary.py` keeps it that way.*
`docker-compose.yml` gives `hotel-agent` the full `.env`, including `INTERNAL_SERVICE_TOKEN`, `PII_HASH_KEY`, `DATABASE_URL` and `LOCAL_JWT_SECRET`. That undoes the network isolation the compose file sets up and contradicts the demo's own story (a partner only sees the public surface).
*Recommendation:* give the hotel agent its own env file with only `GATEWAY_URL`, `HOTEL_*`, `WSO2_*`, model settings and `CORS_ORIGINS`. Longer term, let `cg_hotel` depend on a small client package rather than `cg_common`, so the demo partner shares no code or settings with government services.

**4. Make each gateway call one transaction, and reconcile cross-service writes.**
A booking commits up to five times (key `last_used_at`, booking row, consent use plus idempotency key, audit entry, meter event). If anything fails after the sandbox call, the ministry system has a booking the gateway does not index, or a booking exists without its audit entry.
*Recommendation:* commit the gateway's rows (booking, consent use, idempotency, meter, audit) in one transaction after the sandbox call. Pass the idempotency key to the sandbox so a retried call returns the same PNR rather than booking again. Add a small reconciliation job that compares recent sandbox bookings with `gw.bookings`.

**5. Adopt migrations.** *Done: see architecture.md, section 8.*
Tables are created with `create_all` at start-up, and the gateway patches columns with hand-written `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`. The first column type change or rename on a live database will break.
*Recommendation:* Alembic, one environment per service with its version table in the service's schema. Run migrations as a separate step (a compose job or init container), not in the app lifespan. Also move the A2A task store table from `public.tasks` into the `sov` schema.

**6. Remove AI from the critical path of rule-decided workflows.**
If the model is down, ETA submissions and group permit requests fail with `SERVICE_UNAVAILABLE`, and one failed explanation aborts the whole capacity scan. The rules already decide; the brief only helps the officer.
*Recommendation:* save the case without a brief, mark it "brief unavailable", let the officer decide, and regenerate the brief in the background. Do the same for capacity suggestions (create the suggestion, fill the text later). No fake or rule-written brief is needed, which keeps the earlier decision to drop rule-based fallbacks.
*Done: a case reaches the officer with an empty brief and a timeline note, and the sovereign agent fills missing briefs every minute (`fill_missing_briefs`). Capacity suggestions are created with an empty `ai_text` and each scan explains them first (`fill_missing_explanations`). The staff pages say when the AI text is not there yet.*

### P1: scaling and structure

**7. Make background jobs safe with more than one replica.**
The webhook retry loop (gateway) and the capacity scan and policy job (portal) run in every replica, so two replicas send duplicate webhooks and create duplicate suggestions.
*Recommendation:* claim webhook rows one at a time with `SELECT ... FOR UPDATE SKIP LOCKED` and commit per row; run the portal jobs under a PostgreSQL advisory lock so only one replica works per tick.

**8. Add CI.** *Done: `.github/workflows/ci.yml`.*
There is no `.github/` (or other) pipeline. Add one workflow: `ruff check`, `ruff format --check`, `pytest` with PostgreSQL and Redis service containers, and `pnpm build` plus `oxlint` for both web apps.

**9. Replace the gateway's generic ministry passthroughs with typed routes.**
Officer operations travel portal, gateway, sandboxes, and the gateway's `ops.py` (536 lines) mostly forwards and audits. Routing all writes through the gateway is the right call (one audit and event point), but `GET`/`POST /internal/wildlife/{path:path}` forwards any path under a prefix with no schema.
*Recommendation:* keep the gateway as the only writer to ministry systems, give the wildlife routes typed request models like the railways ones, and move the forwarding and audit pattern into one helper in `services/`.
*Done: `cg_gateway/ministries/` holds one adapter per ministry and is the only code that calls them. Wildlife has typed routes (a citizen may ask for a refund only on a permit they own; the approver is the signed officer), railway routes have their own router, and `services/actions.record_action` audits and publishes every change. The sovereign agent now reaches ministries only through sovereign-only gateway routes, and the sandboxes accept only the gateway.*

**10. Give A2A routes an explicit owner type.**
Citizen tasks store the citizen's `user_ref` in `A2ARoute.partner_id`, and the code branches on `partner_id.startswith("usr_")`. Add `owner_type` (`partner` or `citizen`) and `owner_id`.

**11. Filter the staff event stream.**
`GET /events` on the portal sends every event to every signed-in staff member. Filter by permission and department, as the partner stream already filters by partner.
*Done: `cg_portal/event_access.py` gives each event type a visibility rule; unlisted types are hidden.*

**12. Tighten the partner event stream.**
The gateway's `GET /events` takes the token from a query parameter (tokens in URLs end up in logs) and does not check that the agent key is live or the partner not revoked. Partner agents can send headers, so require the `Authorization` header and run the same partner and key checks as MCP.
*Done: header only, approved partner and live key required (`live_partner_agent`), and the stream ends on revocation.*

**13. Add a readiness check.**
`/healthz` always returns ok, and compose health checks depend on it. Add `/readyz` that checks PostgreSQL and Redis, and point orchestration at it.

**14. Split per-service settings.**
Every service loads one `Settings` with every secret. Keep the shared base for common values and give each service its own subclass with only what it uses, so a service cannot read secrets it does not need and missing values fail at start-up.

**15. Move transaction control out of repositories.**
Most repositories expose `commit()`, and routes call it several times. Commit once per request in the route or service (unit of work) and let repositories only query and add.

### P2: maintainability

16. **Large files.** `apps/ceylongate/src/views/staff/capacity-page.tsx` (1283 lines) and `portal/routers/supervisor.py` (446 lines, capacity suggestions plus all railways operations) should split by concern: a `railways` router for trains, runs and bookings, and page sub-components. *Done: the portal's `routers/railways.py` (`/railways/*`) holds trains, runs and bookings, and `supervisor.py` keeps capacity suggestions and the load chart. The page is split into `views/staff/railways/` (demand, fleet and bookings sections, one train form for adding and editing, the service-window form); `capacity-page.tsx` keeps the header, figures and tabs.*
17. **Sandbox MCP servers.** `/mcp/railways` and `/mcp/wildlife` have no consumer outside tests, and the wildlife server calls router functions directly. Decide whether officer-side MCP is on the roadmap; if not, remove them. If so, have them call `services/` like the routers. *Done: officer tools are an MCP server on the gateway (`/internal/mcp`), reached through the portal's `/mcp/officer` with a staff sign-in and limited to the officer's department; they share `services/operations.py` with the staff routes. The sandbox MCP servers are removed.*
18. **Citizen fallback text.** The "assistant offline" message is English in the Sinhala and Tamil entries of `citizen_ai/runtime.py`; it needs proper translations.
19. **ADK `LoopAgent` is deprecated** in favour of `Workflow`; plan the move once `Workflow` can host `LlmAgent` sub-agents.
20. **Web env prefix.** `NEXT_PUBLIC_*` is left over from Next.js; rename to `VITE_*` (or `CG_PUBLIC_*`) when convenient.
21. **Sandbox realism.** Seat numbers are assigned from the booked count, so after a cancellation the next booking reuses an existing passenger's seat numbers. Citizens can file a closure refund for any permit they own, even when the block was never closed (a warden still approves it, so this is low risk).
22. **Unused field.** `Principal.token_id` is never read.

## Decisions (December 2026)

| Topic | Decision | Effect on the recommendations |
|---|---|---|
| Milestone | Finish the demo now; build it so it grows into a ministry pilot without a rewrite | Security work (1, 2, 3) is done now, alongside features, not after the demo |
| Ministry systems | The sandboxes will be replaced by real ministry APIs | The gateway gets one typed adapter per ministry (railways, wildlife, immigration, citizen registry); nothing else calls ministry systems (9) |
| Write path | The gateway is the only writer to ministry systems | Portal keeps going through the gateway; the generic wildlife passthrough becomes typed adapter calls (9) |
| Officer AI | Officer AI tools move to an internal, staff-authenticated MCP endpoint on the gateway | The sandbox MCP servers are removed once the gateway endpoint exists (17) |
| Cinnamon demo | Fully separate partner: own settings and secrets, public MCP, A2A and OAuth only, no shared government code | `cg_hotel` stops depending on `cg_common` and gets its own env file (3) |
| AI outage | Rule-decided cases continue without a brief, marked unavailable, and the brief is regenerated later | Implements 6 as written |
| Identity | Every demo flow runs on real WSO2 Asgardeo; local auth stays for development and tests | Asgardeo set-up for staff MFA, the staff client and MCP audience must be completed (see below) |
| Deployment | Not decided | Keep everything container-based and portable; migrations and jobs run as separate containers |

Asgardeo items to close for the demo: the local `.env` has `STAFF_MFA_REQUIRED=false`, an empty `WSO2_STAFF_CLIENT_ID` and `WSO2_MCP_AUDIENCE_CHECK=false`. All three must be on for staff MFA, staff-app binding and MCP audience checks to work as designed.

## Plan

1. **Foundations:** CI (8) and Alembic migrations (5). *Done.*
2. **Security now:** Cinnamon separated with its own env (3), signed acting-as identity and per-service internal tokens (2), versioned policy push (1). *Done.*
3. **Officer and staff tools (first feature area):** ministry adapters in the gateway (9), officer MCP endpoint on the gateway (17), cases continue without a brief (6), staff event filtering (11), split of `capacity-page.tsx` and the supervisor router (16). *Done.*
4. **Data integrity and scale:** single-transaction gateway calls and reconciliation (4), replica-safe jobs (7), readiness (13).
5. **Remaining areas:** citizen assistant, admin, auditor and partner portal, Cinnamon flow, each verified on Asgardeo.
