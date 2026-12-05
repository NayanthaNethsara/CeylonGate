# Architecture review

Review of the whole repository as of 6 December 2026: what is solid, what has been fixed, and what is still open before CeylonGate runs as a real product. How the system works today is in [architecture.md](architecture.md).

## Summary

The core design is sound and worth keeping: one governed front door, a declarative policy pipeline, consent with sealed traveller tokens, a citizen reserve on every quota, rules that decide and AI that only advises, two-person policy approval, and a hash-chained audit log with signed exports. Each service has the same layers (routers, services, repositories, models), and 182 in-process system tests plus a 17-step end-to-end scenario cover the main flows.

Since the first review the platform has gained migrations, CI, per-service internal tokens with a signed acting identity, versioned policy pushes, a fully separate Cinnamon partner, one typed adapter per ministry with the gateway as the only caller, AI-free critical paths, filtered event streams, officer MCP tools and readiness checks.

What is left is operational: single-transaction gateway writes with reconciliation (4), replica-safe background jobs (7), an explicit owner type on A2A routes (10), per-service settings (14) and transaction control outside repositories (15). None of these block a single-instance demo; 4 and 7 must be done before a pilot runs more than one replica or real money moves.

## Status

Priorities: **P0** before any real deployment, **P1** before scaling or onboarding real partners, **P2** quality and maintainability.

| # | Item | Priority | Status |
|---|---|---|---|
| 1 | Policy changes enforceable only through the two-person flow | P0 | Done: only the portal pushes; versioned snapshots; older pushes refused with `CONFLICT`; `policy.applied` audited; re-pushed every minute |
| 2 | No body-supplied identity on internal routes | P0 | Done: per-service tokens, `internal_only(...)` on every internal route, signed `X-Acting-Identity` |
| 3 | Government secrets out of the partner container | P0 | Done: the hotel agent has its own settings, `.env.hotel`, errors, auth and AI client, and no government code |
| 4 | One transaction per gateway call; reconcile cross-service writes | P0 | **Open** (see below) |
| 5 | Migrations | P0 | Done: Alembic per service, compose migration jobs, `require_current` at start-up |
| 6 | AI off the critical path of rule-decided workflows | P0 | Done: cases and capacity suggestions continue without the model; text is filled in later |
| 7 | Background jobs safe with more than one replica | P1 | **Open** (see below) |
| 8 | CI | P1 | Done: `.github/workflows/ci.yml` |
| 9 | Typed ministry routes instead of generic passthroughs | P1 | Done: `cg_gateway/ministries/`, typed wildlife routes, `record_action`; the sovereign agent goes through the gateway |
| 10 | Explicit owner type on A2A routes | P1 | **Open** (see below) |
| 11 | Filtered staff event stream | P1 | Done: `cg_portal/event_access.py` |
| 12 | Tighter partner event stream | P1 | Done: header-only token, live key, stream ends on revocation |
| 13 | Readiness check | P1 | Done: `/readyz` checks PostgreSQL and Redis; compose health checks and `make health` use it |
| 14 | Per-service settings | P1 | **Open** (see below) |
| 15 | Transaction control out of repositories | P1 | **Open** (see below) |
| 16 | Split large files | P2 | Done: portal `routers/railways.py`; `views/staff/railways/` |
| 17 | Sandbox MCP servers | P2 | Done: officer MCP tools on the gateway (`/internal/mcp`) through the portal's `/mcp/officer`; sandbox servers removed |
| 18 | Citizen fallback text in Sinhala and Tamil | P2 | Done (a native speaker should review the wording) |
| 19 | ADK `LoopAgent` is deprecated | P2 | **Open**: move to `Workflow` once it can host `LlmAgent` sub-agents |
| 20 | Web env prefix `NEXT_PUBLIC_*` | P2 | **Open**: rename to `VITE_*` together with every `.env` and build argument, in one change |
| 21 | Sandbox realism (seat reuse, refunds on open blocks) | P2 | Done: seats never reuse a held seat; refunds only on a block closed that day |
| 22 | Unused `Principal.token_id` | P2 | Done: removed, with the unused `display_name` |

## This pass (6 December 2026)

A full sweep for dead code, unneeded complexity and bugs.

| Change | Why |
|---|---|
| **Fixed: `.env.example` client IDs.** `WSO2_CEYLONGATE_CLIENT_ID` and `WSO2_CINNAMON_CLIENT_ID` now hold the local values | Empty values overrode the code defaults, so a fresh local setup refused the Cinnamon guest-token exchange |
| **Fixed: Colombo reporting periods.** Dashboard and billing "today" and "this month" start at Colombo midnight (`cg_gateway/periods.py`) | They started at UTC midnight, so between midnight and 05:30 in Sri Lanka "today" still counted yesterday; three copies of the helper became one |
| **Fixed: stale partner revocation.** The call pipeline reads the partner's status from the database only; a reseed resets the cached flags the event stream reads | The Redis flag had no expiry and survived `make seed`, so after `make scenario` and a reseed the test partner was refused although the database said active |
| **Fixed: `make scenario` without an AI model.** The warden closes the block on Park & blocks when the Command Box is unavailable, and the officer step accepts a case without a brief | The scenario stopped at step 2 on a fresh set-up with no `GOOGLE_API_KEY` |
| **Fixed: seat numbers** (21) and **closure refunds** (21) | A cancellation let the next booking take a seat another passenger held; a refund could be filed for a permit on an open block |
| **Fixed: offline message** (18) | Sinhala and Tamil users got the English text |
| **Added: `/readyz`** (13) | `/healthz` answered ok while PostgreSQL or Redis was down, and compose health checks relied on it |
| **Simplified: one clock per service.** `cg_portal.clock.today` and `cg_sandboxes.common.now_colombo` | Five copies of `_today()` in the portal and a second time-injection style (`now_fn`) in the sandboxes, each patched separately by the tests |
| **Simplified: `Action.writes`** | Sandbox-key simulation picked write tools by matching name suffixes |
| **Moved: the ADK model factory** from `cg_common` to `cg_portal/citizen_ai/model.py` | The portal is its only user, and `cg_common` does not depend on Google ADK |
| **Removed dead code** | `Principal.token_id` and `display_name`, `load_case` and `add_rule_value` in the sovereign agent, Cinnamon's unused `separator.tsx`, SQLite patterns in `.gitignore`, `make seed-pg` (same as `make seed`) |
| **Docs** | Run guide ([running.md](running.md)) and manual verification guide ([verification.md](verification.md)); corrected the hotel model key and a setting that no longer exists |

## Open items

**4. Make each gateway call one transaction, and reconcile cross-service writes.**
A booking commits up to five times (key `last_used_at`, booking row, consent use plus idempotency key, audit entry, meter event). If anything fails after the sandbox call, the ministry system has a booking the gateway does not index, or a booking exists without its audit entry.
*Recommendation:* commit the gateway's rows (booking, consent use, idempotency, meter, audit) in one transaction after the sandbox call. Pass the idempotency key to the sandbox so a retried call returns the same PNR. Add a small reconciliation job that compares recent sandbox bookings with `gw.bookings`.

**7. Make background jobs safe with more than one replica.**
The webhook retry loop (gateway), the capacity scan and policy job (portal) and the brief job (sovereign agent) run in every replica. The capacity scan already tolerates duplicates (unique target), but two gateway replicas would send duplicate webhooks.
*Recommendation:* claim webhook rows with `SELECT ... FOR UPDATE SKIP LOCKED` and commit per row; run the portal and sovereign jobs under a PostgreSQL advisory lock so one replica works per tick.

**10. Give A2A routes an explicit owner type.**
Citizen tasks store the citizen's `user_ref` in `A2ARoute.partner_id`, and the code branches on `partner_id.startswith("usr_")`.
*Recommendation:* add `owner_type` (`partner` or `citizen`) and `owner_id` with a migration.

**14. Split per-service settings.**
Every service loads one `Settings` with every field. Keep a shared base and give each service a subclass with only what it uses, so a missing value fails at start-up and a service cannot read settings it does not need.

**15. Move transaction control out of repositories.**
Most repositories expose `commit()`, and some routes commit several times. Commit once per request in the route or service and let repositories only query and add. Best done together with 4.

**Other gaps found in this pass**

- `POST /citizen/bookings/{id}/decline-alternative` (a closure refund without the assistant) has no button in the web app; citizens can only reach refunds through the assistant today.
- The officer MCP tools change ministry systems directly, so those changes appear in the audit log but not in the Command Box history.

## Decisions (December 2026)

| Topic | Decision | Effect on the recommendations |
|---|---|---|
| Milestone | Finish the demo now; build it so it grows into a ministry pilot without a rewrite | Security work (1, 2, 3) is done now, alongside features, not after the demo |
| Ministry systems | The sandboxes will be replaced by real ministry APIs | The gateway has one typed adapter per ministry; nothing else calls ministry systems (9) |
| Write path | The gateway is the only writer to ministry systems | Portal and sovereign agent go through typed gateway routes (9) |
| Officer AI | Officer AI tools are an internal, staff-authenticated MCP endpoint on the gateway | Done (17) |
| Cinnamon demo | Fully separate partner: own settings and secrets, public MCP, A2A and OAuth only, no shared government code | Done (3) |
| AI outage | Rule-decided cases continue without a brief, marked unavailable, and the brief is regenerated later | Done (6) |
| Identity | Every demo flow runs on real WSO2 Asgardeo; local auth stays for development and tests | Asgardeo set-up for staff MFA, the staff client and the MCP audience must be completed (below) |
| Deployment | Not decided | Keep everything container-based and portable; migrations and jobs run as separate containers |

Asgardeo items to close for the demo: `STAFF_MFA_REQUIRED=true`, `WSO2_STAFF_CLIENT_ID` set to the staff app, and `WSO2_MCP_AUDIENCE_CHECK=true` once Asgardeo puts the MCP resource in agent tokens' `aud`. All three are needed for staff MFA, staff-app binding and MCP audience checks to work as designed.
