# CeylonGate Architecture

CeylonGate separates **Sovereign Government Infrastructure** from **External B2B Partners** at the network, database, protocol, and identity layers.

## System Boundaries

- **Inside Gov (`gov-net`, PostgreSQL `postgres-gov`):** `gov-mcp-gateway` (`:8000`), `agents-gov` (`:8001`), and `ceylongate` (`:3000`). Holds ministry records (`park_blocks`, `wildlife_permits`, `train_schedules`, `train_bookings`, `immigration_records`), `pdpa_audit_logs`, and sovereign ADK session state.
- **Outside Gov (`b2b-net`, PostgreSQL `postgres-b2b`):** `agent-b2b` (`:8002`) and `cinnamon-concierge` (`:3001`). Holds only its own ADK conversation sessions and has zero direct database credentials or internal MCP access.
- **Edge Bridge (`edge-net`):** Allows HTTP-only communication between `agent-b2b` and the sovereign edge endpoints (`/mcp/public/` and `/a2a/immigration`).

## Hybrid Exposure Matrix (MCP + A2A)

| Domain | Exposure | Protocol | Endpoint | Metering |
|---|---|---|---|---|
| Wildlife Status (`Yala-1`, `Yala-2`, `Yala-5`) | Public Read | MCP Resource (`gov://wildlife/yala/status`) | `/mcp/public/` | `LKR 0` |
| Railways Availability | Public Read | MCP Tool (`search_train_schedules`) | `/mcp/public/` | `LKR 0` |
| Wildlife Permits & Train Bookings | Public Consented Write | MCP Tools (`issue_wildlife_permit`, `book_train_seat`) | `/mcp/public/` | `LKR 50` (B2B) / `LKR 0` (Citizen) |
| Officer State Updates | Sovereign Internal Write | MCP Tool (`update_park_block_status`) | `/mcp/internal/` | `LKR 0` |
| Immigration ETA Verification | Opaque Cross-Agent Policy | A2A JSON-RPC -> Sovereign Agent -> `/mcp/internal/` (`check_eta_status`) | `/a2a/immigration` | `LKR 0` |

## System Diagram

```mermaid
flowchart TB
    subgraph Web["Frontend Applications"]
        CG_UI["CeylonGate Portal (:3000)<br/>Officer | Citizen | Oversight"]
        B2B_UI["Cinnamon Life Concierge (:3001)<br/>Travel Chat + Consent Modal"]
    end

    WSO2["WSO2 Asgardeo Identity Platform<br/>OAuth 2.1 + PKCE + Scoped Consent + RS256 JWKS"]

    subgraph B2B["External B2B Zone"]
        AGENT_B2B["Cinnamon Concierge Agent (:8002)<br/>ADK + Gemini"]
        DB_B2B[("postgres-b2b (:5433)")]
    end

    subgraph GOV["Sovereign Government Zone"]
        AGENT_GOV["Sovereign Gov Agents (:8001)<br/>Officer | Citizen | Immigration A2A"]
        GW["Gov MCP Gateway (:8000)<br/>FastMCP + Governance + Metering"]
        DB_GOV[("postgres-gov (:5432)<br/>Ministries + PDPA Audit")]
    end

    CG_UI <-->|"OAuth 2.1 PKCE"| WSO2
    B2B_UI <-->|"OAuth 2.1 PKCE"| WSO2

    CG_UI -->|"Officer & Citizen API"| AGENT_GOV
    CG_UI -->|"Audit, Metrics & Parks API"| GW
    B2B_UI -->|"Concierge Chat API"| AGENT_B2B

    AGENT_B2B -->|"External MCP /mcp/public"| GW
    AGENT_B2B -->|"A2A + Bearer JWT"| AGENT_GOV
    AGENT_GOV -->|"Internal & Public MCP"| GW

    GW -.->|"JWKS Verify"| WSO2
    AGENT_GOV -.->|"JWKS + Client Credentials"| WSO2

    AGENT_B2B --> DB_B2B
    AGENT_GOV --> DB_GOV
    GW --> DB_GOV
```

## Runtime Demo Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Officer as Yala Warden (:3000)
    actor Tourist as Tourist (:3001)
    participant B2B as Cinnamon Agent (:8002)
    participant WSO2 as WSO2 Asgardeo
    participant A2A as Gov Immigration A2A (:8001)
    participant GW as Gov MCP Gateway (:8000)
    participant DB as postgres-gov (:5432)

    Officer->>GW: "Close Yala Block 1 for 3 days due to flooding"
    GW->>WSO2: Verify officer RS256 JWT (gov-mcp-internal, mcp:update_park_status)
    GW->>DB: UPDATE park_blocks SET status='CLOSED' WHERE block_code='Yala-1'
    GW-->>Officer: Confirmed + PDPA audit logged (LKR 0)

    Tourist->>WSO2: Approves scoped consent (gov-mcp-public)
    WSO2-->>B2B: Issues short-lived JWT with public mcp:* scopes
    Tourist->>B2B: "Plan 5-day Ella & Yala trip, check visa GB9948210, book train & permit"
    B2B->>A2A: A2A message/send (Verify ETA GB9948210)
    A2A->>GW: Internal MCP check_eta_status (autonomous agent client_credentials)
    GW-->>A2A: ETA VALID verdict
    A2A-->>B2B: Minimal eligibility verdict returned
    B2B->>GW: External MCP read gov://wildlife/yala/status + book_train_seat + issue_wildlife_permit
    GW->>DB: Verify open block (pivots from Yala-1 to Yala-5), rate-limit, hash passport ID, meter +LKR 50
    GW-->>B2B: PNR + Wildlife Permit ID
    B2B-->>Tourist: Complete adapted itinerary & booking confirmations
```

## PDPA & Governance Controls

- **Dual-Identity Attribution:** Supports both RFC 8693 `act.sub` delegation claims and registered partner `client_id` attribution (`WSO2_B2B_CLIENT_IDS` / `WSO2_CINNAMON_CLIENT_ID`), logging both `subject` and `actor_agent_id` in `pdpa_audit_logs`.
- **Identity Hashing:** Passport numbers and citizen IDs passed to bookings/permits are hashed with SHA-256 (`hash_identity`) before storage.
- **Anti-Scalping Rate Limiter:** `SlidingWindowRateLimiter` caps repeated bookings per `(actor_key, identity_hash)` and records `DENIED` audit events when triggered.
- **Runaway-Retry Guard:** ADK runner loops cap turns at `MAX_AGENT_EVENTS = 20` and instruct agents not to loop on denied/failed MCP calls.
