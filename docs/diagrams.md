# CeylonGate Technical Architecture Diagrams

## 0. Overview

Who uses CeylonGate, the one front door every call passes through, and where AI runs. Each box names what it does for privacy, security, scalability or capability. Citizen data stays inside the government network.

```mermaid
flowchart TB
  citizen["<b>Citizens</b><br/>web, voice, Assist a Citizen counter<br/>Sinhala, Tamil, English, Singlish"]
  officer["<b>Officers and auditors</b><br/>workbench, field updates, oversight"]
  subgraph pnet["Partner network: zero government secrets"]
    partner["<b>Licensed businesses</b><br/>demo: Cinnamon concierge and fleet<br/>public HTTPS only, like any partner"]
  end
  caddy["<b>Caddy edge</b><br/>TLS, HSTS, blocks /internal and /docs<br/>only trusted forwarder"]
  idp["<b>Identity</b><br/>WSO2 Asgardeo in the demo<br/>ThunderID self-hosted, next"]

  subgraph gov["Government network: citizen data stays here"]
    portal["<b>Gov Portal API</b><br/>ADK citizen and officer workflows<br/>PiiVault tokenises NIC, passport, phone<br/>verifier, writes wait for Confirm"]
    gw["<b>CeylonGate Gateway</b><br/>sole entry, sole writer to ministries<br/>11-step policy pipeline<br/>sealed single-use consent, 30% citizen quota<br/>LKR metering, signed webhooks"]
    sov["<b>Sovereign Agent</b><br/>A2A approvals<br/>rules decide, AI drafts the brief<br/>ES256-signed outcomes"]
    min["<b>Ministry adapters</b><br/>Railways, Wildlife, Immigration<br/>sandboxes today, 1-to-1 swap"]
    bus["<b>Outbox + Redis Streams</b><br/>stateless APIs and workers scale xN<br/>advisory locks, dedupe, dead letters"]
    data[("<b>PostgreSQL</b><br/>4 schemas, splittable<br/>SHA-256 audit chain")]
    ai["<b>Gemma 4 + ShieldGemma</b><br/>vLLM in gov-net, pilot-ready<br/>Gemini API in the live demo"]
  end

  partner -- "MCP: instant bookings, metered fee<br/>A2A: visa and permit requests" --> caddy
  citizen --> caddy
  officer --> caddy
  caddy --> gw
  caddy --> portal
  citizen -. "approve partner consent" .-> gw
  portal -- "citizen calls, 0 LKR<br/>signed acting identity" --> gw
  gw -- "A2A" --> sov
  gw --> min
  gw & portal & sov --> bus
  bus --> data
  portal -. "tokenised prompts" .-> ai
  sov -.-> ai
  citizen & officer & partner -.-> idp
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

Stateless API containers scale horizontally (`RUN_WORKERS=false`). Background workers coordinate through PostgreSQL advisory locks and Redis consumer groups: `docker-compose.yml` runs them as separate `*-worker` containers, and the single-host `docker-compose.prod.yml` runs the same jobs inside the API containers. The partner agent shares no network with government services: it reaches the gateway and receives webhooks only through the public domains. One flag switches between open-source self-hosting (`AI_STACK=self_hosted`) and the hosted demo (`AI_STACK=google`).

```mermaid
flowchart TB
  internet(("Internet / Cloudflare"))

  subgraph edge["edge-net"]
    caddy["Caddy (TLS, HSTS, blocks /internal, /local, /docs)<br/>the only forwarder the APIs trust"]
  end

  subgraph partner["partner-net (zero gov secrets, no gov services)"]
    hotel["hotel-agent :8100<br/>own .env.hotel, public MCP, A2A, consent and SSE only"]
  end

  subgraph gov["gov-net (internal government network)"]
    apis["Stateless APIs xN: Gateway :8000, Portal :8030, Sovereign :8020"]
    workers["Workers xN: PG advisory locks + Redis consumer groups"]
    data[("PostgreSQL 16 (schemas gw, sbx, sov, portal) + Redis 7")]
    adapters["Typed ministry adapters (sandboxes :8010, 1-to-1 live API swap)"]
    ai["AI and IdP: self-hosted (--profile selfhost: vLLM Gemma 4, ShieldGemma, Whisper, eSpeak NG, ThunderID) or hosted demo (Gemini API + Asgardeo)"]
  end

  internet --> caddy
  caddy --> apis
  caddy --> hotel
  hotel -- "public HTTPS: MCP + A2A + SSE" --> internet
  apis -- "signed webhooks: https, public addresses only" --> internet
  apis & workers --> data
  apis --> adapters
  apis -.-> ai
```

| Capability             | `AI_STACK=self_hosted` (Code Default, Open-Source)      | `AI_STACK=google` (Hosted Demo)                                 |
| ---------------------- | ------------------------------------------------------- | --------------------------------------------------------------- |
| Reasoning & ADK Agents | `vLLM` serving `google/gemma-4-31b-it` in `gov-net`     | Gemini API (`gemini-3.5-flash-lite`, no GPUs in the demo)       |
| Voice Input (STT)      | `google/gemma-4-e4b-it` + `faster-whisper-medium`       | Gemini API (`gemini-2.5-flash`)                                 |
| Safety & Read-Aloud    | `google/shieldgemma-9b` + `espeak-ng`                   | Regex + optional Model Armor / Google Cloud TTS                 |
| Identity & MFA         | Self-hosted `ThunderID` (`thunderid:8090`), sign-in adapter pending | WSO2 Asgardeo                                       |
| Cross-Border Egress    | Zero (all PII and inference stay in-country)            | Tokenized prompts only (`PiiVault` masks NICs/phones/passports) |
