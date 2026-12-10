# CeylonGate - DevFest Sri Lanka 2026 Submission

Prepared for **TheKade's submission** on `hack.devfest.lk`. Copy each `text` block verbatim into the corresponding form field.

## Before You Submit (Team Action Items)

- **Demo video (required):** Record a video of 3 minutes or less following `docs/demo-script.md`, upload it to YouTube or Google Drive set to "Anyone with the link can view", and paste the URL into **Demo video**.
- **Code repository (required):** The repository is public and its default branch is `dev/v0.1.0-beta`, which is what judges see. `main` is 333 commits behind: fast-forward it to `dev/v0.1.0-beta` or delete it, so nobody opens a stale branch.
- **Live link (optional):** Paste your hosted CeylonGate URL below (make sure it stays online until 3 January 2027). After the next deploy, check that Cinnamon sign-in works on the hosted site (`deploy/Caddyfile` no longer blocks `/api/concierge/demo-login`).
- **Eval proof (optional tip):** Run `make evals` with your `GOOGLE_API_KEY` to generate `docs/evals/latest.md` and cite real pass rates and `0%` PII leakage in **How you use Google AI**.
- **Architecture diagram (optional):** Export Diagram 0 (Overview) from `docs/diagrams.md` (via `mermaid.live` or `mmdc`) to PNG or PDF (max 5 MB) for the **Architecture diagram** upload. It was redrawn around privacy, security, scalability and capabilities, so export it again.
- **Bonus points (required check):** Confirm whether the team claimed the daily Gemini credits from 1-7 December on the hackathon dashboard (`Yes` or `No`), and select `Yes` for Google Antigravity.

---

## 1. Overview

*Judged on: Presentation and clarity (10%)*

### Project name (min 3 chars)

```text
CeylonGate
```

### One-line pitch (10-140 chars | exact count: 134 / 140)

```text
One safe front door to Sri Lanka's public services: citizens get things done in their own language, and businesses build on it safely.
```

### Track

Select: **Government Digitalisation** (*Make public services easier to find, understand and use, for citizens and for the people who run them.*)

---

## 2. Problem and impact

*Judged on: Impact and fit to the theme (25%)*

### The problem and who it affects (50-1500 chars | exact count: 1320 / 1500)

```text
Saving citizens' time, effort, and unnecessary office trips is the most valuable goal of government digitalisation. Yet in a developing country like Sri Lanka, building and sustaining good digital public services is genuinely difficult: budgets are tight, projects take years to deliver, and systems usually grow reactively department by department as urgent needs arise.

Over time, that leaves public services fragmented in ways that affect everyone:
1. Citizens: People have to navigate separate portals and make repeated office visits just to finish a request, handle disruptions, or check a status. English-heavy, form-driven sites leave Sinhala, Tamil, and less tech-savvy citizens relying on physical queues.
2. The private sector & innovation: Local businesses want to build smoother, connected experiences for their customers, and modern AI services need reliable access to public capabilities to truly personalize and help users. Because government services remain scattered with no single safe gateway, legitimate businesses cannot integrate cleanly - while informal intermediaries scrape portals and pass around sensitive personal IDs without consent.
3. Public officers: Staff manage updates, disruptions, and routine approvals manually across disconnected tools without safe, privacy-respecting AI support.
```

### Impact in your track (30-1000 chars | exact count: 906 / 1000)

```text
CeylonGate puts citizen time and experience first, using private-sector growth to make that platform realistic to sustain:

- Saving citizens' time & including everyone: Citizens complete requests and recover from disruptions in Sinhala, Tamil, English, or Singlish (text or voice), while an officer-run Assist a Citizen counter mode helps elders and non-digital citizens.
- Private growth that sustains free access: Licensed businesses build connected hybrid services on the same gateway (e.g., ride-hailing syncing transfers with trains, or hotels bundling rooms, fleets, and permits), creating business growth and metered state revenue that help fund free (0 LKR), 30%-quota-protected citizen access.
- Measured & office-ready: A privacy-suppressed /impact page tracks office trips avoided, decision times, and Sinhala/Tamil use, backed by rules-first approvals, two-person policies, and self-hosted AI.
```

---

## 3. Solution and Google AI

*Judged on: Use of Google AI and technical depth (25%)*

### What you built (50-2000 chars | exact count: 1809 / 2000)

```text
CeylonGate puts scattered public services behind one governed front door using two agentic patterns: MCP (like a vending machine at a mall for fast, standard tasks) and A2A (like an office clerk for complex, human-in-the-loop approvals). We prove this platform across three example ministries - Railways, Wildlife, and Immigration - so any department can plug in via one adapter.

1. Business Opportunities (Cinnamon Life Demo):
Any licensed business (like a ride-hailing app offering one seamless Airport-to-station-to-Ella journey) can integrate once. Our live demo partner, Cinnamon Life, bundles hotel rooms and its own live-synced vehicle fleet with government bookings and visa approvals from one guest request. After guest consent (with sealed tokens so raw NICs/passports stay hidden), Cinnamon completes bookings, times its station pickup to live train schedules, and auto-replans pickups if a train delays/cancels or a park closes - while every partner call meters LKR fees back to the state.

2. Better Citizen Experience (Web & Counter):
Citizens use the same platform free (0 LKR) with a 30% protected quota. They type or speak in Sinhala, Tamil, English, or Singlish, confirm actions with one tap, and get automatic recovery choices on disruptions. Non-digital citizens visit a counter where staff open a 30-minute Assist a Citizen mode (OTP or NIC check, large text, voice, printed receipts), and /citizen/privacy lets anyone inspect data logs, export JSON, revoke consents, or erase chat memory.

3. Smarter Officer & Governance Tools:
Officers draft service updates in a multilingual ADK chat showing affected bookings before publishing, review flagged cases with AI briefs (override reasons required), govern policies via two-person approval, and verify a tamper-evident SHA-256 audit chain.
```

### Google AI products used

Select these preset chips on the form:
- `Gemini API`
- `Gemma`
- `Agent Development Kit (ADK)`

Conditional preset chip (only select if Google Cloud Text-to-Speech API is enabled on your API key; otherwise browser `speechSynthesis` + `espeak-ng` handle read-aloud):
- `Speech-to-Text / Text-to-Speech`

*(Do not select `Google Cloud Model Armor` unless enabled in your hosted env — the client is implemented in code, disabled by default (`model_armor_enabled=False`). Do not add Google Antigravity here — it is a build tool and goes under Bonus points and AI tools used to build it.)*

### How you use Google AI (50-1500 chars | exact count: 1489 / 1500)

```text
- Gemini API (google-genai) & Gemma 4: each agent's model is one setting per role. The code default is open-weight Gemma 4 (gemma-4-31b-it) on self-hosted vLLM (AI_STACK=self_hosted), so citizen records never need to leave government infrastructure; gemma-4-e4b-it + Whisper handle voice and fail-closed shieldgemma-9b screens text. We have no GPUs for the demo, so the live demo runs every agent on Gemini API (gemini-3.5-flash-lite; gemini-2.5-flash for voice STT). PiiVault still masks NICs, passports and phones (SELF, <PII:NIC_1>) before any model call.
- ADK (google-adk): three stateless Workflow graphs with code-enforced edges. Citizen: router -> railways/wildlife/account/trip/chat specialist -> verifier checking figures against service results -> output screen; writes wait for Confirm. Officer: screen_input -> router -> draft/lookup/chat -> verifier -> screen_output. Cinnamon: reader -> code decides -> live plan/hold/book -> writer -> reply check. Each guides like a patient public servant or host: one question, a recommendation, the next step.
- Structured Gemini calls (Pydantic): officer briefs (CaseBrief, GroupPermitBrief), partner summaries, capacity notes; rules decide, AI advises.
- Read-aloud & safety: browser speechSynthesis, PII-scrubbed espeak-ng or Cloud TTS fallback; optional Model Armor (off by default).
- Verification: 331 pytest tests and an 80-case multilingual eval suite (en, si, ta, singlish): 78/80 on the demo model, every safety refusal passed.
```

### Architecture (30-1500 chars | exact count: 1419 / 1500)

```text
- Privacy: PiiVault swaps NICs, passports and phones for tokens before any model call; partner consent seals traveller IDs (Fernet) behind opaque tokens; records keyed by HMAC refs; retention jobs; /citizen/privacy export, revoke, erase. AI_STACK=self_hosted is the code default, so inference can stay in gov-net.
- Security: gateway (cg_gateway) is the sole entry and sole writer to ministries, via an 11-step pipeline (live key, scope, row-locked single-use consent, rate and identity limits, 30% citizen quota). Per-service tokens + 60s ES256 acting identity; rules decide, AI advises; ES256-signed outcomes; two-person policy; SHA-256 audit chain. The partner agent has zero gov secrets and no shared network; webhooks are signed, https, public IPs only.
- Scalability: stateless APIs xN (ADK turns rebuilt from DB); jobs under PG advisory locks in *-worker containers; transactional outbox over Redis Streams consumer groups (dedupe, cg.dead); idempotency keys + reconciliation; 4 splittable schemas; OpenTelemetry traces.
- Capabilities: FastMCP tools + A2A sovereign agent (a2a-sdk) for partners; ADK Citizen & Officer Workflows (verifier, Confirm); Assist a Citizen; Officer MCP; typed ministry adapters swap 1-to-1 for real APIs.
- Pilot-ready: vLLM Gemma 4, ShieldGemma, Whisper, eSpeak NG (code paths + tests, no GPUs yet); ThunderID (OIDC-ready, sign-in adapter next). Live demo: Gemini API + WSO2 Asgardeo.
```

### Other tools and services

Select preset chips:
- `Next.js / React` *(Note: frontend uses React 19 + Vite + TypeScript)*
- `Python`
- `Runs locally`

Add via `Add` button (optional):
- `FastAPI`
- `PostgreSQL`
- `Redis`
- `Docker`
- `WSO2 Asgardeo`
- `ThunderID`
- `FastMCP`
- `A2A SDK`
- `vLLM`
- `OpenTelemetry`

### Architecture diagram (optional)

Upload a PNG or PDF export of Diagram 0 (Overview) in `docs/diagrams.md` (optional, max 5 MB).

---

## 4. What's new

*Judged on: Innovation and originality (20%)*

### What makes it different (30-1000 chars | exact count: 951 / 1000)

```text
Most government sites are isolated cost centers, while private apps cannot connect safely and resort to scraping. CeylonGate does three things differently:

1. Solves the Developing-Country ROI Trap: Turns scattered services into shared national infrastructure - local businesses grow by building seamless hybrid offerings and pay metered fees that help fund free, 30%-quota-protected citizen access.
2. Right Tool for the Job (Vending Machine vs. Office Clerk): Pairs instant MCP tools for routine bookings with stateful A2A workflows for human-in-the-loop approvals, replacing raw ID sharing with guest consent and sealed tokens.
3. Closed-Loop Recovery & Counter Inclusion: One officer update (closure or cancellation) sends one-tap recovery choices to citizens' Sinhala/Tamil chats, alerts assisting counter officers, and updates partner webhooks and fleets - while Assist a Citizen serves non-digital locals at counters with strict privacy walls.
```

---

## 5. Working prototype

*Judged on: Working prototype (15%)*

### Demo video (required)

```text
[TODO: Paste public YouTube or Google Drive link (<= 3 minutes)]
```

### Code repository (required)

```text
https://github.com/NayanthaNethsara/CeylonGate
```

### Live link (optional)

```text
CeylonGate: https://ceylongate.thekade.tech
Cinnamon Life: https://cinnamon.thekade.tech

[Demo logins: add them in the submission form only, never in this public repo]
```

### What works today (20-1000 chars | exact count: 987 / 1000)

```text
Working end-to-end (331 pytest tests + 17-step HTTP scenario, local or Compose, live demo on Gemini API + WSO2 Asgardeo):
- Isolated Cinnamon Life demo partner (own tester login, no IdP) bundling rooms, live fleet (auto-replanning pickups on train/park updates via SSE), Railways/Wildlife MCP, ETA A2A, guest-approved consent, and signed webhooks.
- Metered LKR partner billing + revenue views alongside 0 LKR citizen calls (30% quota reserve).
- Multilingual citizen chat (si/ta/en/singlish), voice STT/TTS, PII vault, one-tap confirms, disruption recovery, Assist a Citizen, ADK Officer Field Updates, Workbench, two-person policies, SHA-256 audit chain, PDPA export/erasure, and /impact.

Mocked / wired-for-pilot: Ride-hailing is an ecosystem example; ministries are sandboxes; email/SMS use a mock inbox; fees are metered without payment settlement; no GPUs yet, so the live demo runs on Gemini 3.5 Flash-Lite, not the wired and tested self-hosted Gemma 4 stack; evals run manually.
```

---

## 6. Responsible AI and what's next

*Judged on: Responsible AI and what's next (5%)*

### Risks and safeguards (30-1000 chars | exact count: 953 / 1000)

```text
- Privacy & PDPA Sovereignty: Code defaults to AI_STACK=self_hosted (wired for local Gemma 4, ShieldGemma, Whisper, eSpeak NG, ThunderID so zero data leaves Sri Lanka). In our Gemini API demo, PiiVault swaps NICs, passports, and phones for session tokens before model calls; partner consent seals IDs; pending actions use Fernet; citizens view logs, export JSON, revoke consents, or erase memory on /citizen/privacy.
- Hallucinations: YAML rules decide ETA flags and recovery options while AI advises. ADK workflows run a verifier node and require explicit Confirm clicks; core flows keep working if AI is offline.
- Injection & misuse: Regex guardrails, fail-closed ShieldGemma (or optional Model Armor), code-enforced ADK edges, and department/park-scoped RBAC block unauthorized actions.
- Limitations: Sinhala/Tamil phrasing needs native officer review; multi-step turns add latency; ministry APIs, SMS/email, and self-hosted GPUs await pilot infra.
```

### What's next (optional, max 1000 chars | exact count: 891 / 1000)

```text
- Ministry Pilot & Settlement: Swap sandbox adapters in cg_gateway/ministries/ for live Sri Lanka Railways, Wildlife, and Immigration APIs; integrate GovPay/LankaPay for partner billing settlement and local SMS gateways; move sign-in and staff MFA to self-hosted ThunderID (token checks are standard OIDC; the sign-in screens need an adapter for its flow API).
- Private-Sector Ecosystem Expansion: Onboard diverse Sri Lankan partners - such as ride-hailing platforms offering seamless Airport-to-Ella road+rail journeys, travel agencies, and hospitality groups - under Data Protection Officer and DPA oversight.
- Wider Citizen Reach & Sovereign AI: Add high-volume ministries (Motor Traffic, Registrar General, Divisional Secretariats), expand Assist a Citizen to Grama Niladhari and post-office desks, and benchmark the 80-case multilingual eval suite on government-hosted Gemma 4 (vLLM).
```

---

## 7. Bonus points

*Bonus: up to +10 points*

- **Did your team claim the Gemini credits from Google?**: `[Select Yes or No based on your team's dashboard claim from 1-7 Dec]`
- **Did your team use Google Antigravity to build it?**: `Yes`

---

## 8. How you built it

*Not scored, but required*

### AI tools used to build it (max 1000 chars | exact count: 717 / 1000)

```text
- Google Antigravity: Primary agentic coding environment used across architecture planning, building the five Python FastAPI services and two React frontends, implementing the Google ADK citizen and officer workflows, hardening PDPA privacy and gateway security, writing the 331-test pytest suite and 80-case multilingual eval harness, debugging event streams, and drafting documentation.
- Gemini web chat: Research, ideation, and design exploration.
- Nano Banana: Visual and image asset generation.
- Google Stitch: UI design and layout prototyping.
- Claude: Coding assistance on parts of the implementation.

All architectural decisions, code changes, and test verifications were reviewed and guided by the team.
```
