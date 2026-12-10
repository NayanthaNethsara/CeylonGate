# CeylonGate - DevFest Sri Lanka 2026 Submission

Prepared for **TheKade's submission** on `hack.devfest.lk`. Copy each `text` block verbatim into the corresponding form field.

## Before You Submit (Team Action Items)

- **Demo video (required):** Record a video of 3 minutes or less following `docs/demo-script.md`, upload it to YouTube or Google Drive set to "Anyone with the link can view", and paste the URL into **Demo video**.
- **Code repository (required):** Confirm `https://github.com/NayanthaNethsara/CeylonGate` is public, merge/push `chore/wildlife-finalize` to `main`, and refresh `README.md` so the quickstart and feature summary reflect the latest work (ADK officer field updates workflow, assisted counter mode, Cinnamon vehicle fleet, closure refunds, 258 tests, 80-case evals).
- **Live link (optional):** Paste your hosted CeylonGate URL below (make sure it stays online until 3 January 2027).
- **Eval proof (optional tip):** Run `make evals` with your `GOOGLE_API_KEY` to generate `docs/evals/latest.md` and cite real pass rates and `0%` PII leakage in **How you use Google AI**.
- **Architecture diagram (optional):** Export Diagram 1 from `docs/diagrams.md` (via `mermaid.live` or `mmdc`) to PNG or PDF (max 5 MB) for the **Architecture diagram** upload.
- **Bonus points (required check):** Confirm whether the team claimed the daily Gemini credits from 1-7 December on the hackathon dashboard (`Yes` or `No`), and select `Yes` for Google Antigravity.

---

## 1. Overview

*Judged on: Presentation and clarity (10%)*

### Project name (min 3 chars)

```text
CeylonGate
```

### One-line pitch (min 10 chars)

```text
Centralized, open-source government gateway for the agentic era: licensed businesses pay metered fees to build seamless hybrid services, funding free Sinhala, Tamil, and English public services for citizens and officers.
```

### Track

Select: **Government Digitalisation** (*Make public services easier to find, understand and use, for citizens and for the people who run them.*)

---

## 2. Problem and impact

*Judged on: Impact and fit to the theme (25%)*

### The problem and who it affects (50-1500 chars | exact count: 1241 / 1500)

```text
Building software and AI systems in Sri Lanka shows firsthand how public services grow reactively in isolated silos. As a citizen, I am tired of juggling disconnected portals and office queues; as an AI engineer, building reliable, personalized agentic flows for Sri Lanka is nearly impossible when ministry capabilities are scattered with no central gateway. This hits four groups daily:

1. Growing economies & local businesses: Treating public IT solely as a cost center drains budgets, while licensed Sri Lankan businesses (ride-hailing apps, hotels, tour operators) are locked out of official APIs and stuck offering single-mode services instead of seamless hybrid journeys that also pay fees back to the state.
2. Everyday citizens: Group safari permits, park-closure refunds, train rebookings, and status follow-ups require repeated office visits across Railways, Wildlife, and Immigration.
3. Sinhala, Tamil & non-digital citizens: English-first, form-heavy portals exclude local-language speakers and elders, pushing them back to physical queues.
4. Public officers & security: Informal bots hoard seats and collect raw NIC/passports without consent, while officers handle disruptions manually without safe, PDPA-compliant AI tools.
```

### Impact in your track (30-1000 chars | exact count: 937 / 1000)

```text
CeylonGate turns public digitalisation into shared infrastructure with short- and long-term ROI:

- Dual ROI & business growth: Metered partner gateway fees generate recurring revenue while letting firms expand into hybrid services (e.g., ride-hailing syncing road transfers with rail, or hotels bundling rooms, fleets, safaris, and visas) - funding free (0 LKR), 30%-quota-protected citizen access.
- Fewer trips, publicly measured: Citizens book, rebook, and recover from disruptions in chat with working-day reminders/escalations (2026 Sri Lanka holiday calendar). Live /impact metrics (suppressing cohorts under 5) track office trips avoided (2 per group permit/refund, 1 per disruption/reschedule), decision times, one-tap confirms, and Sinhala/Tamil share.
- Works for everyone: Sinhala/Tamil/English/Singlish chat, voice STT/TTS, Assist a Citizen counter mode, rules-first governance, two-person policies, and self-hosted PDPA AI.
```

---

## 3. Solution and Google AI

*Judged on: Use of Google AI and technical depth (25%)*

### What you built (50-2000 chars | exact count: 1874 / 2000)

```text
CeylonGate centralizes government services behind one governed gateway using two complementary protocols: MCP (like a vending machine at a mall for instant, deterministic lookups/bookings) and A2A (like a clerk at an office for complex, human-in-the-loop approvals).

1. Private Partner Ecosystem (Cinnamon Life Demo):
Any licensed business - such as a ride-hailing app offering one seamless Airport-to-station-to-Ella journey - can integrate once with CeylonGate. Our working prototype, Cinnamon Life, bundles hotel rooms and its live-synced vehicle fleet with Railways (MCP), Wildlife (MCP), and Immigration ETA (A2A) from one guest request. After OAuth 2.1 OBO guest consent (using sealed traveller tokens so raw NICs/passports stay hidden), Cinnamon books the room, train, safari, ETA, and station pickup automatically, and listens to live government SSE events to re-plan fleet pickups if trains delay/cancel or blocks close. Every partner call is metered in LKR for government revenue.

2. Citizens (Direct Web & Assisted Counter):
Citizens use the same gateway at 0 LKR fee with a 30% quota reserve. They chat or speak in Sinhala, Tamil, English, or Singlish/Tanglish, confirm sealed plans with one tap, and get proactive SMS/email and in-chat recovery choices on disruptions. Non-digital citizens visit a counter for a 30-minute Assist a Citizen session (OTP or NIC check, large-text UI, voice, printed receipts). On /citizen/privacy, citizens view data logs, export JSON, revoke consents, or erase chat memory.

3. Public Officers, Admins & Auditors:
Officers use a multilingual ADK Field Updates chat (plus manual screens and Officer MCP) to draft closures/cancellations grounded in affected-booking counts, decide flagged ETA/group-permit cases with AI briefs (override notes required), govern policies via two-person approval, and verify the SHA-256 audit chain.
```

### Google AI products used

Select these preset chips on the form:
- `Gemini API`
- `Gemma`
- `Agent Development Kit (ADK)`
- `Speech-to-Text / Text-to-Speech`

Optional (add via `Add` button if you include cloud safety screening):
- `Google Cloud Model Armor`

### How you use Google AI (50-1500 chars | exact count: 1394 / 1500)

```text
- Agent Development Kit (ADK): Powers two stateless, DB-backed workflows in gov_portal_api. The Citizen Assistant uses an ADK LoopAgent (citizen_coordinator delegating to railways, wildlife, and account sub-agents plus request tools, paired with a verifier checking grounding, language, and PII hygiene). Officer Field Updates uses an ADK Workflow graph (screen_input -> officer_router -> drafting/lookup/chat -> officer_verifier -> screen_output) with code-enforced routing and guardrails no prompt can bypass.
- Open-Weight Gemma & Gemini API (google-genai): Designed self-hosted and open-source first (AI_STACK=self_hosted default). Open-weight gemma-4-31b-it runs on local vLLM inside gov-net or via Gemini API for hosted demos, powering both ADK workflows, structured Pydantic officer briefs (CaseBrief, GroupPermitBrief), partner summaries, capacity explanations, and Cinnamon concierge.
- Voice & Safety: Open-weight gemma-4-e4b-it + faster-whisper-medium (or gemini-2.5-flash in cloud mode) transcribes Sinhala/Tamil/English/Singlish audio at temp 0.0 into strict JSON. Regex guardrails + fail-closed open-weight shieldgemma-9b (or optional Google Cloud Model Armor) screen prompts and outputs.
- TTS: Local open-source espeak-ng or Google Cloud TTS (si-LK, ta-IN, en-GB, PII-scrubbed).
- Evaluation: 80-case multilingual eval suite (20 each in en, si, ta, singlish) + 258 pytest tests.
```

### Architecture (30-1500 chars | exact count: 1431 / 1500)

```text
- Interfaces: Two React 19 + Vite + TypeScript apps: apps/ceylongate (citizen, consent, workbench, assisted counter, admin, auditor, partner, /impact) and apps/cinnamon-concierge (isolated concierge & fleet UI).
- Back-end (Python 3.12 / FastAPI):
  1. gateway (cg_gateway): Sole public partner entry; FastMCP ("vending machine" tools), A2A proxy, consent, webhooks, SSE. Runs an 11-step pipeline (auth, partner, key/IP/env, kill switch, scope, idempotency, OBO consent, rate/traveller limits, 30% citizen quota, execute) via ministry adapters; meters LKR fees in gw.meter_events.
  2. sandboxes (cg_sandboxes): Internal Railways, Wildlife, Immigration, Citizen Registry stand-ins.
  3. sovereign_agent (cg_sovereign): Internal A2A ("office clerk" via a2a-sdk); YAML rules decide, AI drafts briefs, ES256 JWS signs outcomes.
  4. gov_portal_api (cg_portal): ADK agents, assisted counter, timers/retention, /impact, Officer MCP bridge.
  5. hotel_agent (cg_hotel): Separate partner container calling MCP/A2A + GET /events SSE, zero gov code/secrets.
- Data: PostgreSQL 16 (schemas gw, sbx, sov, portal; SHA-256 audit chain) + Redis 7 (rate limits, SSE, Streams cg.cases/tasks/notify/dead).
- Open-Source Self-Hosted Default (--profile selfhost): vLLM (Gemma 4 31B/E4B), ShieldGemma 9B, Whisper, eSpeak NG, and WSO2 Identity Server 7.0 (OAuth 2.1, OBO, MFA) inside gov-net; switchable to Gemini API / Asgardeo Cloud for hosted demos.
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
- `FastMCP`
- `A2A SDK`
- `vLLM`
- `OpenTelemetry`

### Architecture diagram (optional)

Upload a PNG or PDF export of Diagram 1 in `docs/diagrams.md` (optional, max 5 MB).

---

## 4. What's new

*Judged on: Innovation and originality (20%)*

### What makes it different (30-1000 chars | exact count: 947 / 1000)

```text
Existing Sri Lankan portals are siloed cost centers, while private apps cannot integrate and resort to scraping. CeylonGate introduces three differences:

1. Centralized, Self-Funding Agentic DPI: Turns public services into shared infrastructure - licensed firms expand into hybrid products (e.g., road+rail ride-hailing, or our working hotel+fleet+rail+safari+ETA Cinnamon demo) while paying metered fees that help fund free, 30%-quota-protected citizen access.
2. Right Protocol for the Job (Vending Machine vs. Office Clerk): Pairs MCP for instant deterministic transactions with A2A for stateful, human-in-the-loop decisions, backed by OBO consent and sealed traveller tokens.
3. Open-Source & Sovereign by Default: Defaults to self-hosted open-weight Gemma 4, ShieldGemma, Whisper, eSpeak NG, and open-source WSO2 Identity Server 7.0 inside gov-net for PDPA privacy (zero cross-border egress), with rules-first decisions and Assist a Citizen.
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
[TODO: Paste your hosted CeylonGate URL (keep running until 3 Jan 2027)]
```

### What works today (20-1000 chars | exact count: 951 / 1000)

```text
Working end-to-end (258 pytest tests + 17-step live HTTP scenario, local or Docker Compose):
- Isolated Cinnamon Life partner app bundling rooms, live-synced vehicle fleet (auto-replanning pickups on train delays/cancellations and park closures via SSE), Railways/Wildlife MCP, ETA A2A, OBO consent, and signed webhooks.
- Metered LKR partner billing and revenue dashboards alongside 0 LKR citizen calls with a 30% quota reserve.
- Multilingual citizen assistant (Sinhala/Tamil/English/Singlish), voice STT/TTS, PII vault, one-tap confirms, and disruption recovery.
- Assisted Counter Mode, ADK Officer Field Updates, Sovereign A2A Workbench, two-person policies, SHA-256 audit chain, PDPA export/erasure, /impact, and 80-case evals.

Mocked / boundaries: Ride-hailing is an ecosystem example (Cinnamon is the live demo); ministry APIs are internal sandboxes; email/SMS use a mock inbox; fees are metered without payment settlement; local JWT default.
```

---

## 6. Responsible AI and what's next

*Judged on: Responsible AI and what's next (5%)*

### Risks and safeguards (30-1000 chars | exact count: 956 / 1000)

```text
- Privacy & Open-Source Sovereignty (PDPA No. 9 of 2022): Defaults to AI_STACK=self_hosted using open-weight Gemma 4, ShieldGemma, Whisper, eSpeak NG, and WSO2 Identity Server 7.0 inside gov-net so zero citizen data leaves Sri Lanka. PiiVault swaps NICs, passports, and phones for session tokens; partner consent seals documents; pending actions use Fernet; citizens view access logs, export JSON, revoke consents, or erase memory on /citizen/privacy.
- Hallucinations: YAML rules decide ETA flags and recovery options while AI advises. ADK workflows run a verifier node and require explicit Confirm clicks; core flows keep working if AI is offline.
- Injection & misuse: Regex guardrails, fail-closed ShieldGemma (or Model Armor), code-enforced ADK edges, and department/park-scoped RBAC block unauthorized actions.
- Limitations: Sinhala/Tamil phrasing needs native officer review; multi-step turns add latency; ministry APIs and SMS/email are sandboxed.
```

### What's next (optional, max 1000 chars | exact count: 796 / 1000)

```text
- Ministry Pilot & Settlement: Swap sandbox adapters in cg_gateway/ministries/ for live Sri Lanka Railways, Wildlife, and Immigration APIs; integrate GovPay/LankaPay for partner billing settlement and local SMS gateways; complete WSO2 Asgardeo/IS staff MFA rollout.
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
- Google Antigravity: Primary agentic coding environment used across architecture planning, building the five Python FastAPI services and two React frontends, implementing the Google ADK citizen and officer workflows, hardening PDPA privacy and gateway security, writing the 258-test pytest suite and 80-case multilingual eval harness, debugging event streams, and drafting documentation.
- Gemini web chat: Research, ideation, and design exploration.
- Nano Banana: Visual and image asset generation.
- Google Stitch: UI design and layout prototyping.
- Claude: Coding assistance on parts of the implementation.

All architectural decisions, code changes, and test verifications were reviewed and guided by the team.
```
