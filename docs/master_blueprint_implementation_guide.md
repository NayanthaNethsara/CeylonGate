# CeylonGate — Master Blueprint & Implementation Guide

> **Instructions for AI Coding Agents (Antigravity):**  
> 1. Read `AGENTS.md` at the repository root first and strictly follow all coding, structure, and style rules defined there.  
> 2. Treat this document as a **rough starting guide and baseline vision, not a rigid source of truth**. Do **not** blindly generate the entire codebase at once.  
> 3. Review this plan critically—if you spot simpler, cleaner, or more scalable patterns (or anything over-engineered for our **Dec 10** deadline), **push back and discuss your suggestions with me first**.  
> 4. Once we agree on the foundation, we will **build iteratively, phase by phase**, verifying each layer before moving to the next.

---

## 1. Competition Context, Judging Rubric & Deadlines

* **Event:** Google DevFest Sri Lanka 2026 — **Track 1: Government Digitalisation**
* **Team Size:** 2 to 4 members (teams lock **Dec 5, 11:59 PM**)
* **Submission Deadline:** **Thu, Dec 10, 2026 (11:59 PM)** — Public GitHub repo, 3-minute max demo video of the working prototype, and filled-in submission template (no pitch deck; live hosting is a bonus).
* **Finalists Announced:** Mon, Dec 21, 2026 (8–10 finalists)
* **Main Conference Presentation:** Sun, Jan 3, 2027 (Monarch Imperial)

### Judging Weights & Bonus Strategy
| Criterion | Weight | How We Win It |
|---|---|---|
| **Impact & Fit to Theme** | 25% | Solves real Sri Lankan friction (wasted trips, outdated park/office info), works in Sinhala/Tamil for non-tech-savvy citizens, and introduces a sustainable B2B-funded economic model. |
| **Use of Google AI & Tech Depth** | 25% | Google ADK (`McpToolset`, `to_a2a()`, `RemoteA2aAgent`), Gemini API, config-driven swap to self-hosted Gemma, and hybrid MCP + A2A orchestration. |
| **Innovation & Originality** | 20% | Moves beyond static portals and RAG chatbots to **Agent-Ready Digital Public Infrastructure (DPI)** with live operational state and WSO2 dual-identity governance. |
| **Working Prototype** | 15% | Real end-to-end MCP & A2A calls, live database state updates, real OAuth 2.1 consent checks, and live revenue metering (no hardcoded chat scripts). |
| **Presentation & Clarity** | 10% | One unified 4-tab web app demonstrating a single, continuous 3-minute loop. |
| **Responsible AI & What's Next** | 5% | Data sovereignty (sovereign Gov zone), PDPA alignment (core obligations take effect **Jan 1, 2027**), scoped consent, immutable audit logs, and anti-scalping controls. |
| **Bonus Points** | **+10 pts** | **+5 pts:** Claim 12-hour Gemini credits (Dec 1–7) and attach proof.<br>**+5 pts:** Build in **Google Antigravity** and attach a workspace screenshot. |

---

## 2. Core Vision & Problem Statement

### The Problem
1. **Fragmented, Static Public Services:** Completing real-world tasks—planning a trip across Sri Lanka or sorting out paperwork for a job abroad—requires navigating disconnected ministries (Immigration, Railways, Wildlife, Police, RMV) whose websites are frequently outdated (e.g., sudden Yala block closures or regional passport backlogs).
2. **Digitalisation as a Pure Cost Center:** Government portals cost public money to build and maintain without generating direct revenue or enabling private businesses to build value-added services on top.
3. **Outdated "Command-Only" Automation:** Basic chatbots that only answer FAQs or execute single commands ("book a train ticket") fail when real life involves multi-step dependencies and sudden disruptions.
4. **Exclusion of Non-Tech-Savvy Citizens & Public Officers:** Citizens still make wasted trips due to missing documents or wrong attestations, while public officers cannot publish live operational changes without waiting for IT teams.

### Our Vision
We are **not** building another centralized web portal or a simple FAQ chatbot. We are building an **open, governed, agent-ready public service layer** (an AI-native extension of Sri Lanka's National Data Exchange / NDX concept):
* **Goal-Oriented Planning:** Users state broad goals (*"Plan my 5-day trip to Ella and Yala"* or *"Sort out my paperwork for a job in Dubai"*). Agents reason across departments, handle dependencies in order, and adapt automatically to real-world disruptions.
* **Live Operational Truth:** Ministries publish real-time conditions (closures, office backlogs) that connected agents immediately adapt to.
* **Win-Win Economic Model:** Private businesses (hotels, travel agencies, banks, fleet operators) pay a small, metered fee per verified transaction to embed government services into their own customer assistants. That revenue sustainably funds free, voice-first, accessible services for local citizens.

---

## 3. Stakeholder Value

| Stakeholder | What They Get |
|---|---|
| **Local Citizens** | Free, voice-first assistance in Sinhala, Tamil, and English. Fewer wasted trips, automatic document photo pre-checks, and step-by-step planning for complex life events. |
| **Private Businesses & Tourists** | Hotels (e.g., Cinnamon Life) and local enterprises can offer seamless, end-to-end experiences—bundling visas, train tickets, park permits, and stays in one flow without broken portals or scalpers. |
| **Public Officers** | A zero-IT way to publish live rule changes or closures in plain language, plus full oversight of partner access and consent logs. |
| **The Government** | A recurring B2B revenue stream from commercial integrations, reduced counter congestion, and full sovereignty over citizen data. |

---

## 4. System Boundary & Hybrid Protocol Matrix (MCP + A2A)

### Inside Gov vs. Outside Gov
Think of this like a national payment switch (LankaPay) or power grid:
* **Inside Gov (Owned by the State):** Ministry backends (3 mocked sandboxes), National Gov MCP Gateway, Sovereign Gov Agents (A2A Immigration Agent, Officer Publisher, Citizen Free Assistant), WSO2 Identity/Consent Plane, and the Gov Oversight Dashboard.
* **Outside Gov (Private Ecosystem):** Private businesses like **Cinnamon Life Concierge** (or travel agencies, banks, leasing companies). The government does **not** build or host their agents. We build a lightweight (~50–80 lines) Cinnamon Life agent purely as a **demo consumer**—just like a payment gateway hackathon team builds a sample checkout page so judges can watch a real transaction go through.

### Hybrid Exposure Matrix (Why Both MCP and A2A)
* **External MCP (`/mcp/public`):** For deterministic public state (park closures, train schedules) and straightforward, metered bookings.
* **External A2A → Sovereign Gov Agent → Internal MCP (`/mcp/internal`):** For sensitive PII and policy-heavy services (Immigration/passport records). External companies never touch internal Immigration tools directly; they delegate tasks over **A2A** to the Sovereign Gov A2A Agent, which stays opaque and enforces national policy behind the firewall.

| Ministry / Service | Exposed Externally? | Protocol | Purpose |
|---|---|---|---|
| **Wildlife (Yala)** — Live park status & permits | Yes (`/mcp/public`) | **External MCP** | Live MCP Resource (`gov://wildlife/yala/status`) + metered permit tool. |
| **Railways (Kandy–Ella)** — Schedules & seat booking | Yes (`/mcp/public`) | **External MCP** | Structured availability lookup + metered booking tool (returns mock PNR). |
| **Immigration / Citizen Records** | **No** (`/mcp/internal` only) | **External A2A** → Gov Agent → Internal MCP | Sensitive PII & eligibility rules. External agents negotiate via A2A with the Sovereign Gov Agent. |

---

## 5. Architecture Diagrams

### 5.1 System Architecture (Separated Services)

```mermaid
flowchart TB
    subgraph UI["1. Unified Demo Frontend (Next.js — Port 3000)"]
        direction LR
        T1["Tab 1: Officer Command Box<br/>(Plain-Language Text)"]
        T2["Tab 2: Cinnamon Life Concierge<br/>(Chat + WSO2 Consent Modal)"]
        T3["Tab 3: Citizen Assistant<br/>(Sinhala Voice Mic + Doc Upload)"]
        T4["Tab 4: Gov Oversight Dashboard<br/>(Live Audit & LKR Revenue)"]
    end

    subgraph IAM["2. Identity & Consent Plane (WSO2 Agent ID)"]
        WSO2["WSO2 Identity Server / Platform<br/>- OAuth 2.1 + PKCE + Scoped Consent<br/>- Dual-Identity JWT (sub=Human, act=Agent)<br/>- JWKS Validation & Partner Revocation"]
    end

    subgraph AGENTS["3. Agent Runtime Layer (Google ADK)"]
        direction LR
        subgraph B2B_ZONE["Private B2B Zone (Port 8002)"]
            A_B2B["Cinnamon Life Agent<br/>(ADK + Gemini API)<br/>McpToolset + RemoteA2aAgent"]
        end
        subgraph GOV_ZONE["Sovereign Gov Zone (Port 8001)"]
            A_GOV_A2A["Gov Immigration A2A Agent<br/>(ADK to_a2a() + Auth)"]
            A_OFF["Officer Publisher Agent<br/>(ADK + Gemini/Gemma)"]
            A_CIT["Citizen Voice/Doc Agent<br/>(ADK + Gemini/Gemma)"]
        end
    end

    subgraph GATEWAY["4. National Gov MCP Gateway (FastMCP — Port 8000)"]
        MW["Governance Middleware<br/>1. Validate WSO2 JWT & Scopes<br/>2. Anti-Scalping Rate Limiter<br/>3. PDPA Audit & LKR Metering"]
        PUB["/mcp/public (External MCP)<br/>- Wildlife Status & Permits<br/>- Railways Schedules & Seats"]
        INT["/mcp/internal (Internal-Only MCP)<br/>- Immigration Slots & Rules<br/>- Officer State Updates"]
    end

    subgraph DATA["5. Sandbox Ministries & Logs (SQLite / PostgreSQL)"]
        direction LR
        D_DWC[("Wildlife DB")]
        D_SLR[("Railways DB")]
        D_IMM[("Immigration DB")]
        D_AUD[("PDPA Audit &<br/>Revenue DB")]
    end

    %% UI Connections
    T1 --> A_OFF
    T2 --> A_B2B
    T3 --> A_CIT
    T4 -. "Live Poll / WS" .-> D_AUD

    %% Auth & Consent
    T2 <--> |"OAuth 2.1 + PKCE"| WSO2
    A_B2B <--> |"Delegated JWT"| WSO2
    A_CIT <--> |"Citizen Free Token"| WSO2
    A_OFF <--> |"Officer Token"| WSO2
    MW -. "JWKS Verify" .-> WSO2
    A_GOV_A2A -. "JWKS Verify" .-> WSO2

    %% Hybrid Protocol Flows
    A_B2B --> |"A2A (JSON-RPC + Bearer JWT)"| A_GOV_A2A
    A_B2B --> |"External MCP (Streamable HTTP)"| MW
    A_GOV_A2A --> |"Internal MCP"| MW
    A_OFF --> |"Internal MCP"| MW
    A_CIT --> |"Internal + Public MCP"| MW

    %% Inside Gateway
    MW --> PUB
    MW --> INT
    MW --> |"Log Consent + Fee (LKR 50 / LKR 0)"| D_AUD

    %% DB Connections
    PUB --> D_DWC
    PUB --> D_SLR
    INT --> D_DWC
    INT --> D_IMM
```

### 5.2 End-to-End Runtime Sequence (The 3-Minute Demo Loop)

```mermaid
sequenceDiagram
    autonumber
    actor Officer as Yala Warden (Tab 1)
    actor Tourist as Tourist (Tab 2)
    participant B2B as Cinnamon Life Agent<br/>(ADK + Gemini)
    participant WSO2 as WSO2 Agent ID<br/>(OAuth 2.1)
    participant A2A as Gov Immigration<br/>A2A Agent
    participant GW as Gov MCP Gateway<br/>(FastMCP)
    participant DB as Sandbox Ministries<br/>& Audit DB

    Note over Officer,DB: Phase 1: Zero-IT Live State Publishing (Sovereign Gov Side)
    Officer->>GW: "Close Yala Block 1 for 3 days due to flooding" (via Officer Agent)
    GW->>WSO2: Verify Officer JWT & admin scope
    GW->>DB: UPDATE park_blocks SET status='CLOSED' WHERE block='Yala-1'
    GW-->>Officer: Live MCP Resource updated

    Note over Tourist,DB: Phase 2: Adaptive Planning (A2A Visa Check + MCP Live State)
    Tourist->>B2B: "Plan my 5-day Ella & Yala trip, check visa, and book everything"
    B2B->>A2A: A2A message/send (Verify Tourist ETA/Visa eligibility) + JWT
    A2A->>GW: Internal MCP (/mcp/internal) -> check_eta_status
    GW-->>A2A: ETA valid (no extension needed)
    A2A-->>B2B: Visa cleared (internal DB never exposed)

    B2B->>GW: External MCP (/mcp/public) -> Read gov://wildlife/yala/status
    DB-->>B2B: Yala Block 1 = CLOSED, Block 5 = OPEN
    B2B-->>Tourist: "Block 1 is flooded. Pivoting to Block 5 + Kandy-Ella train. Approve?"

    Note over Tourist,DB: Phase 3: Scoped Consent, Execution & Revenue Metering
    Tourist->>WSO2: Approves scoped consent (mcp:book_train, mcp:issue_permit)
    WSO2-->>B2B: Issues short-lived Dual-Identity JWT (sub=Tourist, act=CinnamonLife)

    B2B->>GW: External MCP Tools (book_train_seat, issue_wildlife_permit) + JWT
    GW->>WSO2: Validate JWT signature (JWKS) & tool scopes
    GW->>DB: Check rate limit + Insert mock PNR & Permit ID
    GW->>DB: Log PDPA Consent Audit + Meter B2B Fee (+LKR 50)
    GW-->>B2B: Confirmed PNR + Permit ID
    B2B-->>Tourist: Complete itinerary & confirmations delivered
```

---

## 6. Tech Stack & Config-Driven Model Strategy

* **Backend Language:** **Python 3.11+** managed as a unified **`uv` workspace** (chosen over Go for first-class Google ADK, FastMCP, and WSO2 Agent ID Python quickstart support).
* **MCP Gateway:** `fastmcp` over Streamable HTTP transport (`/mcp/public` and `/mcp/internal`).
* **Agent Framework & Protocols:** `google-adk[a2a,mcp]`
  * `McpToolset` with `StreamableHTTPConnectionParams` and `use_mcp_resources=True`.
  * `to_a2a()` to expose the Sovereign Gov Immigration Agent (`/.well-known/agent-card.json`).
  * `RemoteA2aAgent` (with custom `httpx` auth header injection) for the Cinnamon Life client.
* **Identity & Consent:** **WSO2 Agent ID** (Identity Platform SaaS free tier for rapid Dec 10 dev; architected for drop-in swap to self-hosted open-source WSO2 Identity Server in production). Provides OAuth 2.1 + PKCE, scoped consent, dual-identity JWTs (`sub` + `act`), and instant partner revocation.
* **Database:** SQLite (`aiosqlite`) for fast local dev with `seed.py`, swappable to PostgreSQL via `DATABASE_URL` (e.g., managed Postgres on Roar AI Colombo).
* **Frontend:** **Next.js (TypeScript)** — single 4-tab unified demo app.
* **Containerization:** Per-service `Dockerfile`, root `docker-compose.yml`, and `Makefile`.

### Config-Driven LLM Factory (Gemini Early → Gemma on Roar AI Later)
Develop fast using the **Gemini API** across all agents, abstracted behind `packages/core/llm_factory.py` so the sovereign government-side agents can swap to self-hosted **Gemma** (e.g., hosted in Colombo on Roar AI via OpenAI-compatible `LiteLlm`) with a single `.env` change:

```env
# --- Early Stage (Fast Dev with Gemini API) ---
GOV_LLM_PROVIDER=gemini
GOV_LLM_MODEL=gemini-2.5-flash
GOOGLE_API_KEY=your_gemini_key

B2B_LLM_PROVIDER=gemini
B2B_LLM_MODEL=gemini-2.5-flash

# --- Later Stage (Swap Sovereign Gov Side to Gemma on Roar AI Colombo) ---
# GOV_LLM_PROVIDER=openai_compatible
# GOV_LLM_MODEL=openai/gemma-4-12b-it
# GOV_LLM_API_BASE=https://api.roar-ai.com/v1
# GOV_LLM_API_KEY=your_roar_ai_key

DATABASE_URL=sqlite+aiosqlite:///./gov_sandbox.db
MCP_GATEWAY_URL=http://localhost:8000
WSO2_JWKS_URL=https://api.asgardeo.io/t/<org>/oauth2/jwks
```

---

## 7. Proposed Scalable Monorepo Structure

```text
.
├── AGENTS.md                       # Repo rules (read first by Antigravity)
├── Makefile                        # One-command dev, seed, lint, test, docker
├── docker-compose.yml              # Local stack: DB + Gateway + Agents + Web
├── .env.example                    # All configurable URLs, model providers, WSO2 keys
├── pyproject.toml                  # Root uv workspace configuration
│
├── packages/
│   └── core/                       # Shared Python package
│       ├── config.py               # Pydantic Settings (.env loader)
│       ├── llm_factory.py          # Swaps Gemini <-> Roar AI (Gemma) <-> Ollama
│       └── schemas.py              # Shared Pydantic models (Consent, Audit, Booking)
│
├── services/
│   ├── gov-mcp-gateway/            # Port 8000: FastMCP + WSO2 JWT + Metering
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   └── src/
│   │       ├── main.py             # Exposes /mcp/public, /mcp/internal, /api/audit
│   │       ├── auth.py             # WSO2 OAuth 2.1 / JWKS validation & scope checks
│   │       ├── middleware.py       # Rate limiter, PDPA audit logger, LKR metering
│   │       ├── db/
│   │       │   ├── session.py      # SQLite (dev) / PostgreSQL (prod)
│   │       │   ├── models.py       # Wildlife, Railways, Immigration, Governance tables
│   │       │   └── seed.py         # Demo seed data (Yala blocks, Kandy-Ella trains)
│   │       ├── resources/          # Read-only live gov state (MCP Resources)
│   │       └── tools/              # Consent-gated writes (MCP Tools)
│   │
│   ├── agents-gov/                 # Port 8001: Sovereign Gov ADK Agents
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   └── src/
│   │       ├── server.py           # FastAPI + to_a2a() entrypoint
│   │       ├── immigration_a2a.py  # Sovereign Gov A2A Agent (calls /mcp/internal)
│   │       ├── officer_agent.py    # Plain-language state publisher
│   │       └── citizen_agent.py    # Sinhala voice + doc photo pre-check (free tier)
│   │
│   └── agent-b2b/                  # Port 8002: Demo External B2B Agent
│       ├── Dockerfile
│       ├── pyproject.toml
│       └── src/
│           ├── server.py           # FastAPI wrapper for Cinnamon Life chat
│           └── concierge_agent.py  # ADK agent (McpToolset + RemoteA2aAgent)
│
├── apps/
│   └── demo-web/                   # Port 3000: Unified 4-Tab Next.js Frontend
│       ├── Dockerfile
│       ├── package.json
│       └── src/
│           ├── app/
│           │   ├── officer/        # Tab 1: Officer Command Box
│           │   ├── concierge/      # Tab 2: Cinnamon Life Chat + Consent Modal
│           │   ├── citizen/        # Tab 3: Citizen Voice Mic + Doc Upload
│           │   └── dashboard/      # Tab 4: Live PDPA Audit & LKR Revenue Dashboard
│           └── lib/api.ts          # Env-driven API clients
│
└── docs/
    └── architecture.md             # Diagrams & submission notes
```

---

## 8. Governance, Privacy & Scope Boundaries

### Governance & PDPA Safeguards (Effective Jan 1, 2027)
* **Strict Data Sovereignty:** Citizen records and internal rules stay inside the sovereign government zone. External B2B agents never get bulk DB access.
* **Explicit, Scoped Consent:** Every write action requires a short-lived, single-purpose WSO2 delegated token approved by the human user.
* **Immutable Audit Trail:** Every MCP and A2A call logs `sub` (citizen/tourist), `act` (partner agent), scope, timestamp, and fee.
* **Anti-Scalping:** Commercial partners are verified, rate-limited, and bound to passenger identity hashes so bots cannot hoard scenic train inventory.

### Strict Scope Boundaries (What We Mock vs. What We Do NOT Build)
* **Mocked (~10% of effort):** The 3 ministry backends are simple SQLite/Postgres tables returning mock confirmation IDs (e.g., `SLR-8492`).
* **Real (~90% of effort):** The MCP Gateway, A2A Sovereign Agent, WSO2 OAuth 2.1 consent validation, live state publishing, multi-step adaptive planning, Sinhala voice/doc pre-check, and live revenue/audit dashboard.
* **Strictly Out of Scope (Do NOT Build):**
  * No real train seat maps, payment gateways, or credit card forms.
  * No phone/call-center/Twilio or WhatsApp integrations (voice is a single browser mic button on Tab 3 only).
  * No unrelated civic-reporting modules (e.g., broken traffic lights/potholes).
  * No separate A2A server per ministry (build **one** Sovereign Gov A2A Agent).
  * No full user signup/login flows (use pre-seeded demo profiles).

---

## 9. Iterative Build Plan & Timeline (Nov 22 – Dec 10)

| Phase | Target Window | Deliverables |
|---|---|---|
| **Phase 0: Align & Scaffold** | Nov 22 – Nov 23 | Review/critique this guide with Antigravity, finalize foundation, scaffold monorepo, `Makefile`, `.env.example`, and `packages/core` (`config.py`, `llm_factory.py`). |
| **Phase 1: Sandbox DB & Gov MCP Gateway** | Nov 24 – Nov 26 | Build 3 mock ministry tables + `seed.py`, FastMCP `/mcp/public` & `/mcp/internal` endpoints, governance/audit/metering middleware. Verify with MCP Inspector. |
| **Phase 2: Agents & Hybrid A2A/MCP Loop** | Nov 27 – Dec 1 | Build Sovereign Gov agents (`to_a2a()`, Officer, Citizen) and Cinnamon Life B2B agent (`McpToolset` + `RemoteA2aAgent`). Verify Yala-closure re-planning + A2A visa check end-to-end. |
| **Phase 3: WSO2 Auth & 4-Tab Next.js UI** | Dec 2 – Dec 6 | Wire WSO2 Agent ID OAuth 2.1 consent modal, build all 4 tabs (including browser mic for Sinhala voice + doc upload), and connect live Oversight Dashboard. *(Claim Gemini credits Dec 1–7; lock team by Dec 5).* |
| **Phase 4: Polish, Video & Submit** | Dec 7 – Dec 10 | Test swapping Gov agents to Gemma via `.env`, polish Dockerfiles, record 3-minute demo video, capture Antigravity screenshot (+5 pts), and submit before Dec 10, 11:59 PM. |

---

### First Step for Antigravity
Start at **Phase 0**: give me your honest critique of this guide, suggest any better architectural choices or simplifications for our Dec 10 deadline, and wait for my go-ahead before creating files.