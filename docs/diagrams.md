# CeylonGate Technical Architecture Diagrams

## 0. Overview

Who uses CeylonGate, the one front door every call passes through, and where AI runs. Citizen data stays inside the government network.

```mermaid
flowchart TB
  citizen["<b>Citizens</b><br/>web, voice, Assist a Citizen counter<br/>Sinhala, Tamil, English"]
  officer["<b>Officers</b><br/>workbench, field updates"]
  partner["<b>Licensed businesses</b><br/>demo: Cinnamon hotel agent<br/>own network, no gov secrets"]

  subgraph gov["Government network: citizen data stays here"]
    portal["<b>Gov Portal API</b><br/>ADK citizen and officer assistants<br/>PiiVault hides NIC, passport, phone"]
    gw["<b>CeylonGate Gateway</b><br/>the one front door<br/>11 policy checks, consent, LKR metering<br/>tamper-evident audit"]
    sov["<b>Sovereign Agent</b><br/>approvals over A2A<br/>rules decide, AI drafts brief"]
    min["<b>Ministry adapters</b><br/>Railways, Wildlife, Immigration<br/>sandboxes today"]
    ai["<b>Gemma 4 + ShieldGemma</b><br/>self-hosted on vLLM<br/>Gemini API in live demo"]
  end

  partner -- "MCP: instant bookings, metered fee" --> gw
  partner -- "A2A: visa and permit requests" --> gw
  citizen -- "approve partner consent" --> gw
  citizen --> portal
  officer --> portal
  portal -- "citizen calls, 0 LKR" --> gw
  portal -- "officer review and sign-off" --> sov
  gw -- "A2A" --> sov
  gw --> min
  portal -.-> ai
  sov -.-> ai
```

---

## 1. Partner Hybrid Flow: MCP ("Vending Machine") vs. A2A ("Office Clerk")

Licensed businesses use **MCP** for instant bookings and **A2A** for complex human-in-the-loop approvals, with guest consent and sealed tokens so raw passports never leave the government gateway.

```mermaid
sequenceDiagram
  autonumber
  participant Guest as Guest
  participant Partner as Cinnamon Concierge & Fleet
  participant GW as Gateway (11-Step Pipeline)
  participant Min as Ministry Adapters
  participant SOV as Sovereign Agent + Officer

  Guest->>Partner: Request trip (hotel + train + safari + ETA)
  Partner->>GW: MCP search trains & park slots
  Partner->>GW: Request consent (seals passports into tokens)
  Guest->>GW: Approve consent on CeylonGate web

  Note over Partner,Min: Instant bookings via MCP (vending machine)
  Partner->>GW: MCP book train + book safari (consent + OBO)
  GW->>Min: Execute (30% of capacity kept for citizens)
  GW-->>Partner: PNR + permit + LKR fee metered
  Partner->>Partner: Auto-schedule hotel fleet station pickup

  Note over Partner,SOV: Human-in-the-loop via A2A (office clerk)
  Partner->>GW: A2A submit ETA application
  GW->>SOV: Rules run -> clean auto-approved, flagged gets AI brief
  SOV-->>GW: Officer approves -> ES256-signed outcome
  GW-->>Partner: Signed webhook with the outcome

  Note over Partner,GW: Live sync
  GW-->>Partner: SSE state.changed -> auto-replan fleet pickup
```

---

## 2. How Citizen & Officer AI Stay Safe (Dual ADK Workflows)

Both assistants run statelessly on Google ADK `Workflow` graphs where routing, verification loops, and safety guardrails are enforced in code, not prompts.

```mermaid
flowchart LR
  subgraph citizen["Citizen Assistant (cg_portal/citizen_ai)"]
    cIn["Text or Voice (si / ta / en / singlish)"] --> cGuard["Input Guardrails + PiiVault (Masks NIC, Phone, Passport)"]
    cGuard --> cRouter["Router -> Specialist (railways / wildlife / account / trip / chat)"]
    cRouter --> cVer["Verifier (Checks Reply vs. Service Results)"]
    cVer -- "Retry with notes (max 2 rounds)" --> cRouter
    cVer --> cOut["Output Screen -> Confirm Card -> Gateway (0 LKR)"]
  end

  subgraph officer["Officer Field Updates (cg_portal/officer_ai)"]
    oIn["Officer Message (si / ta / en)"] --> oGuard["Input Guardrails"]
    oGuard --> oRouter["Router -> Draft / Lookup / Chat"]
    oRouter --> oVer["Verifier (Checks Grounded Counts & Scope)"]
    oVer -- "Retry with notes" --> oRouter
    oVer --> oOut["Output Screen -> Grounded Draft -> Officer Publishes"]
  end
```

---

## 3. Closed-Loop Disruption Fan-Out

One officer update (closing a park block or cancelling a train) commits atomically with the audit chain and outbox, updating every affected channel at once.

```mermaid
flowchart LR
  op["Officer Update (ADK Chat, Manual UI, or Officer MCP)"] --> gw["Gateway (Update Ministry + Audit Chain + Outbox in 1 TX)"]
  gw --> streams["Redis Streams (cg.cases, cg.tasks, cg.notify)"]

  streams --> cChat["Citizen Chat: One-Tap Move / Refund + Email/SMS + Timers"]
  streams --> cStaff["Counter Officer Inbox: Alerts Officer Who Assisted Walk-In"]
  streams --> pHook["Partner Webhook: Signed booking.disrupted + Next Steps"]
  gw -- "Live SSE" --> pFleet["Partner Fleet: Auto-Replans Station / Park Pickup"]
```

---

## 4. Scalable Deployment & Open-Source Sovereignty

Stateless API containers scale horizontally (`RUN_WORKERS=false`), background workers coordinate via PostgreSQL advisory locks and Redis consumer groups (separate `*-worker` containers in `docker-compose.yml`; the single-host `docker-compose.prod.yml` runs the same jobs inside the API containers), and one flag switches between open-source self-hosting (`AI_STACK=self_hosted`) and the hosted demo (`AI_STACK=google`).

```mermaid
flowchart TB
  subgraph edge["edge-net (Public Edge)"]
    caddy["Caddy Reverse Proxy (TLS, Blocks /internal & /local)"]
    web["CeylonGate Web :3000 & Cinnamon Web :3001"]
  end

  subgraph partner["partner-net (Zero Gov Secrets)"]
    hotel["hotel-agent :8100 (Public MCP, A2A, Consent, SSE Only)"]
  end

  subgraph gov["gov-net (Internal Government Network)"]
    apis["Stateless APIs xN: Gateway :8000, Portal :8030, Sovereign :8020"]
    workers["Workers xN: PG Advisory Locks + Redis Consumer Groups"]
    data[("PostgreSQL 16 (Schemas gw, sbx, sov, portal) + Redis 7")]
    adapters["Typed Ministry Adapters (Sandboxes :8010 -> 1-to-1 Live API Swap)"]
    ai["AI & IdP: Self-Hosted (--profile selfhost: vLLM Gemma 4, ShieldGemma, Whisper, eSpeak NG, ThunderID) or Hosted Demo (Gemini API + Asgardeo)"]
  end

  caddy --> web
  caddy --> apis
  hotel -- "MCP + A2A + SSE" --> apis
  apis & workers --> data
  apis --> adapters
  apis -.-> ai
```

| Capability             | `AI_STACK=self_hosted` (Code Default, Open-Source)      | `AI_STACK=google` (Hosted Demo)                                 |
| ---------------------- | ------------------------------------------------------- | --------------------------------------------------------------- |
| Reasoning & ADK Agents | `vLLM` serving `google/gemma-4-31b-it` in `gov-net`     | Gemini API (`gemma-4-31b-it` / Gemini Flash)                    |
| Voice Input (STT)      | `google/gemma-4-e4b-it` + `faster-whisper-medium`       | Gemini API (`gemini-2.5-flash`)                                 |
| Safety & Read-Aloud    | `google/shieldgemma-9b` + `espeak-ng`                   | Regex + optional Model Armor / Google Cloud TTS                 |
| Identity & MFA         | Self-hosted `ThunderID` (`thunderid:8090`), sign-in adapter pending | WSO2 Asgardeo                                       |
| Cross-Border Egress    | Zero (all PII and inference stay in-country)            | Tokenized prompts only (`PiiVault` masks NICs/phones/passports) |
