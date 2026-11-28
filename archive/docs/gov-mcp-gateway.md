# Sovereign Gov DB & FastMCP Gateway

`services/gov-mcp-gateway` (port `8000`) is the sovereign government data and protocol boundary for CeylonGate. It hosts the three sandbox ministry databases, enforces WSO2 dual-identity JWT/JWKS authentication, logs PDPA audit entries, meters commercial B2B revenue in LKR, and exposes separated public and internal MCP endpoints alongside oversight REST APIs.

---

## 1. Layered Architecture

Code under `services/gov-mcp-gateway/src/gov_mcp_gateway/` is organized into four focused layers:

1. **Database (`db/`)**:
   - `models.py`: SQLAlchemy 2.0 async models (`ParkBlock`, `WildlifePermit`, `TrainSchedule`, `TrainBooking`, `ImmigrationRecord`, `AuditLog`).
   - `session.py`: Async engine and session management via `Settings.resolved_gov_database_url` (`DATABASE_URL` -> `GOV_DATABASE_URL` -> SQLite fallback `sqlite+aiosqlite:///./gov_sandbox.db`), exposing `configure_database`, `init_db`, `close_db`, `open_session`, and `get_db_session`.
   - `seed.py`: Idempotent `seed_database` and CLI runner (`make seed` / `python -m gov_mcp_gateway.db.seed`).
2. **Repositories (`repositories/`)**:
   - `wildlife.py`, `railways.py`, `immigration.py`, and `audit.py` execute typed SQLAlchemy queries against `AsyncSession` without FastAPI or MCP coupling.
3. **Domain & Governance Services (`services/`)**:
   - `governance.py`: `GovernanceError`, `compute_fee_lkr`, SHA-256 `hash_identity`, `SlidingWindowRateLimiter` (`default_rate_limiter`), and `record_audit`.
   - `ministries.py`: `read_yala_status`, `update_park_block`, `issue_wildlife_permit`, `search_trains`, `book_train_seat`, and `check_eta_status`.
4. **Transport & Auth (`auth.py`, `mcp_public.py`, `mcp_internal.py`, `routes/audit.py`, `main.py`)**:
   - `MCPAuthMiddleware` validates bearer tokens per mounted MCP audience and binds `ActorContext` to `current_actor_var`.
   - `execute_mcp_call` enforces required scopes, logs `DENIED` audit rows on `AuthError`, and maps domain/auth exceptions into FastMCP `ToolError` / `ResourceError`.
   - `main.py` initializes and seeds the database during `app_lifespan`, combines both FastMCP lifespans via `AsyncExitStack`, mounts `/mcp/public` and `/mcp/internal`, and includes `audit_router`.

---

## 2. Database Tables & Seeded Demo Data

| Table | Purpose | Seeded Demo Data |
|---|---|---|
| `park_blocks` | Live Yala block operational state | `Yala-1`, `Yala-2`, `Yala-5` (all `OPEN`) |
| `wildlife_permits` | Issued park permits with hashed visitor IDs (`DWC-*`) | Created dynamically |
| `train_schedules` | Kandy–Ella train timetables, seats, and fares | `SLR-1005` (`Podi Menike`, 08:47–15:15, 24 seats, LKR 3000), `SLR-1007` (`Ella Odyssey`, 08:00–14:40, 18 seats, LKR 5000) |
| `train_bookings` | Confirmed mock PNRs (`SLR-*`) with hashed passenger IDs | Created dynamically |
| `immigration_records` | Sensitive ETA/passport records (internal MCP only) | `GB9948210` (`Alice Sterling`, `UK`, `VALID`, `2027-01-15`), `DE4410922` (`Lukas Weber`, `Germany`, `EXPIRED`, `2026-10-01`) |
| `pdpa_audit_logs` | Immutable audit & LKR fee ledger (`sub`, `act.sub`, scope, fee, status) | Logged per gateway operation |

---

## 3. MCP & REST Endpoints

### Public MCP (`/mcp/public`, Audience: `WSO2_PUBLIC_AUDIENCE` / `gov-mcp-public`)

| Kind | Identifier | Required Scope | Behavior |
|---|---|---|---|
| Resource | `gov://wildlife/yala/status` | `mcp:read_wildlife` | Returns current JSON status of Yala blocks (`fee_lkr = 0`) |
| Tool | `search_train_schedules` | `mcp:read_trains` | Searches schedules by optional `origin` / `destination` (`fee_lkr = 0`) |
| Tool | `book_train_seat` | `mcp:book_train` | Enforces rate limit, decrements seats, issues `SLR-*` PNR (`fee_lkr = 50` for delegated B2B, `0` otherwise) |
| Tool | `issue_wildlife_permit` | `mcp:issue_permit` | Rejects `CLOSED` blocks (`409` + `DENIED` audit), enforces rate limit, issues `DWC-*` permit (`fee_lkr = 50` for delegated B2B, `0` otherwise) |

### Internal MCP (`/mcp/internal`, Audience: `WSO2_INTERNAL_AUDIENCE` / `gov-mcp-internal`)

| Kind | Identifier | Required Scope | Behavior |
|---|---|---|---|
| Tool | `update_park_block_status` | `mcp:update_park_status` | Updates block status (`OPEN` or `CLOSED`), reason, and reopen date (`fee_lkr = 0`) |
| Tool | `check_eta_status` | `mcp:check_eta` | Returns minimal ETA eligibility verdict (`found`, `eligible`, `eta_status`, `valid_until`, `notes`) without exposing PII fields (`fee_lkr = 0`) |

### REST Endpoints

- `GET /health`: returns `{"status": "ok", "service": "gov-mcp-gateway"}`
- `GET /api/parks/yala` (`routes/public_data.py`): returns live Yala park block statuses
- `GET /api/trains` (`routes/public_data.py`): returns live Sri Lanka Railways schedules and seat inventory
- `GET /api/auth/whoami`: returns decoded `ActorContext` for any valid bearer JWT
- `GET /api/audit?limit=50`: requires `gov:read_audit` and `gov-mcp-internal` audience; returns recent `pdpa_audit_logs`
- `GET /api/metrics`: requires `gov:read_audit` and `gov-mcp-internal` audience; returns call counts (`total_calls`, `allowed_calls`, `denied_calls`, `commercial_calls`, `free_calls`) and `total_revenue_lkr`
- `GET /api/records/bookings?limit=25`: requires `gov:read_audit` and `gov-mcp-internal` audience; returns recent `wildlife_permits` and `train_bookings` with hashed identity IDs

---

## 4. Governance Rules

- **PDPA Identity Hashing:** Visitor and passenger IDs passed to `issue_wildlife_permit` and `book_train_seat` are normalized and hashed with SHA-256 (truncated to 16 hex characters) via `hash_identity` before persistence.
- **LKR Revenue Metering:** Billable write actions (`issue_wildlife_permit`, `book_train_seat`) charge `50` LKR (`B2B_TRANSACTION_FEE_LKR`) when `actor.is_delegated` is true (`delegated_agent` via `act.sub` or registered partner client IDs in `WSO2_B2B_CLIENT_IDS` / `WSO2_CINNAMON_CLIENT_ID`), and `0` LKR (`FREE_TIER_FEE_LKR`) for direct citizen calls and all read/internal operations.
- **Anti-Scalping Rate Limiter:** `SlidingWindowRateLimiter` defaults to 5 requests per 60 seconds keyed by `(actor_agent_id or subject, hashed_id)`. Breaches log a `DENIED` audit entry and return `429` (`Anti-scalping rate limit exceeded`).

---

## 5. Local Verification

Run the unit and end-to-end gateway test suite (`tests/test_auth.py` and `tests/test_gateway.py`):

```bash
uv run pytest -v
```

Run linting and formatting checks:

```bash
uv run ruff check packages services tests
uv run ruff format --check packages services tests
```

Seed the configured database and run the gateway locally:

```bash
make seed
uv run uvicorn gov_mcp_gateway.main:app --reload --port 8000
```
