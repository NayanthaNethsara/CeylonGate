# WSO2 / Choreo Labs Auth Architecture

CeylonGate uses **Choreo Labs Identity Platform (WSO2 / Asgardeo)** for OAuth 2.1 authentication, scoped consent, and dual-identity agent delegation (`sub` + `act.sub`) across government and external B2B boundaries.

---

## 1. Dual-Identity Claim Model

Incoming bearer JWTs are verified asynchronously against the tenant JWKS endpoint and normalized into `ActorContext` (`packages/core/src/ceylongate_core/auth.py`):

| `actor_type` | JWT Claims | Meaning |
|---|---|---|
| `user` | `sub` only | Human user authenticated directly (no acting agent) |
| `delegated_agent` | `sub` + `act.sub` (`aut: "APPLICATION_USER"`), or `sub` with a registered partner `client_id` in `WSO2_B2B_CLIENT_IDS` / `WSO2_CINNAMON_CLIENT_ID` | External or internal AI agent acting On-Behalf-Of (`OBO`) a consenting human (`is_delegated = True`; explicit `act.sub` takes precedence over `b2b-client:<client_id>`) |
| `autonomous_agent` | `sub` + `aut: "AGENT"` | Headless/sovereign AI agent acting with its own Agent ID (`actor_agent_id = sub`) |

### `ActorContext` Fields & Helpers

- `subject`: Resource owner ID (`sub`)
- `actor_agent_id`: Acting AI agent ID (`act.sub`, or `sub` for autonomous agents)
- `actor_type`: `"user" | "delegated_agent" | "autonomous_agent"`
- `client_id`: OAuth client (`client_id` or `azp`)
- `scopes`: Sorted list of normalized scopes (from `scope` or `scp`)
- `audiences`: Normalized list from `aud`
- `issuer`: Token issuer (`iss`)
- `expires_at`: Expiration epoch (`exp`)
- Helpers: `is_delegated`, `has_scope(scope)`, `has_all_scopes(required_scopes)`

---

## 2. Choreo Labs / WSO2 Console Setup

1. **Resources (API Resources / MCP Scopes):**
   - `ceylongate-public-mcp` (audience: `gov-mcp-public`): `mcp:read_wildlife`, `mcp:read_trains`, `mcp:book_train`, `mcp:issue_permit`
   - `ceylongate-internal-mcp` (audience: `gov-mcp-internal`): `mcp:update_park_status`, `mcp:check_eta`, `gov:read_audit`
2. **Applications (OAuth 2.1 + PKCE):**
   - `ceylongate-gov-portal` (`http://localhost:3000/api/auth/callback`) — authorized for public and internal scopes
   - `cinnamon-life-concierge` (`http://localhost:3001/api/auth/callback`) — authorized for public scopes only
   - Public SPA clients use PKCE (`S256`) and do not have a Client Secret; leave `WSO2_*_CLIENT_SECRET` blank in `.env`.
3. **Agents (`Agents` -> `Create Agent`):**
   - `cinnamon-life-agent` — external B2B agent for delegated OBO flows
   - `gov-immigration-agent` — sovereign government agent for internal MCP calls
4. **Environment Mapping (`.env.example` -> `.env`, gitignored):**
   - `WSO2_BASE_URL`, `WSO2_ISSUER`, `WSO2_JWKS_URL` (`Settings` derives `/oauth2/jwks` and `/oauth2/token` from `WSO2_BASE_URL` when explicit URLs are omitted)
   - `WSO2_PUBLIC_AUDIENCE`, `WSO2_INTERNAL_AUDIENCE`
   - `WSO2_CEYLONGATE_CLIENT_ID`, `WSO2_CEYLONGATE_CLIENT_SECRET`, `WSO2_CINNAMON_CLIENT_ID`, `WSO2_CINNAMON_CLIENT_SECRET`
   - `WSO2_GOV_IMMIGRATION_AGENT_ID`, `WSO2_GOV_IMMIGRATION_AGENT_SECRET`, `WSO2_CINNAMON_AGENT_ID`, `WSO2_CINNAMON_AGENT_SECRET`
   - `NEXT_PUBLIC_WSO2_BASE_URL`, `NEXT_PUBLIC_WSO2_CEYLONGATE_CLIENT_ID`, `NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID`

---

## 3. Core Components & Service Enforcement

- **`packages/core/src/ceylongate_core/config.py`**:
  - `Settings` loads `.env` and provides `resolved_wso2_jwks_url`, `resolved_wso2_issuer`, `wso2_jwks_cache_ttl_seconds` (default `300` seconds), and `wso2_allowed_algorithms` (default `("RS256",)`).
- **`packages/core/src/ceylongate_core/auth.py`**:
  - `JWKSKeyProvider`: fetches and caches JWKS via `httpx.AsyncClient` guarded by `asyncio.Lock`, automatically refreshing on cache expiry or an unknown `kid`. Raises `AuthError(503, ...)` if JWKS is unconfigured or unreachable, and `AuthError(401, ...)` for unknown/missing `kid`.
  - `TokenVerifier`: verifies `RS256` signature, `exp`, `iss` (when configured), and `aud` (when `expected_audience` is specified), returning `ActorContext` or raising `AuthError(401, ...)`.
  - `authorize_actor`: enforces `required_scopes` and `require_delegated_agent`, raising `AuthError(403, ...)`.
- **Service Adapters**:
  - `services/gov-mcp-gateway/src/gov_mcp_gateway/auth.py` and `services/agents-gov/src/agents_gov/auth.py` expose `get_token_verifier()` and `require_auth(...)` FastAPI dependencies.
  - Usage in routes:

```python
@app.get("/api/protected")
async def protected_route(
    actor: Annotated[
        ActorContext,
        Depends(
            require_auth(
                required_scopes=("mcp:book_train",),
                expected_audience="gov-mcp-public",
                require_delegated_agent=True,
            )
        ),
    ],
) -> ActorContext:
    return actor
```

- **Verification Endpoints:** Both `gov-mcp-gateway` (port `8000`) and `agents-gov` (port `8001`) expose `GET /api/auth/whoami`, returning the parsed `ActorContext` for any valid bearer JWT.

---

## 4. Verification Commands

Run unit and endpoint tests (`tests/test_auth.py`):

```bash
uv run pytest -v
```

Run lint and formatting checks:

```bash
uv run ruff check packages services tests
uv run ruff format --check packages services tests
```

Test a live WSO2 token locally against `/api/auth/whoami`:

```bash
uv run uvicorn gov_mcp_gateway.main:app --port 8000
curl -H "Authorization: Bearer <WSO2_ACCESS_TOKEN>" http://localhost:8000/api/auth/whoami
```
