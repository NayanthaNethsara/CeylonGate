# CeylonGate DevFest Sri Lanka 2026 Demo Video Script

Target runtime: **2 minutes 50 seconds** (hard form cap: 3 minutes 00 seconds). Designed around the highest-scoring rubric criteria: Presentation & Clarity (10%), Impact & Fit (25%), Use of Google AI & Tech Depth (25%), Innovation (20%), Working Prototype (15%), and Responsible AI (5%).

---

## 1. Why These 4 Highlight Flows

1. **Hybrid Partner Ecosystem + Dual ROI (`0:20 - 1:05`):** Proves how centralizing government services in the agentic era lets private businesses pay metered fees to build seamless hybrid services (MCP "vending machine" + A2A "office clerk" + Cinnamon's auto-synced vehicle fleet), funding free citizen access.
2. **Multilingual Citizen AI + Non-Digital Inclusion (`1:05 - 1:45`):** Shows the ADK `Workflow` + `PiiVault` working in Sinhala/Singlish/Tamil, sealed one-tap confirmations at `0 LKR` under the `30%` citizen reserve, **Assist a Citizen** counter mode, and `/citizen/privacy`.
3. **Officer AI Workbench + Closed-Loop Disruption (`1:45 - 2:25`):** Shows Gemma 4 advisory briefs for flagged Immigration ETAs and the ADK `Workflow` graph for Warden field updates — closing a park block once and watching citizen chat recovery options and Cinnamon's partner webhook/fleet react automatically.
4. **Audit Integrity, Impact & Self-Hosted Open-Source Sovereignty (`2:25 - 2:50`):** Proves PDPA compliance, SHA-256 hash-chain verification, live `/impact` metrics, and `docker compose --profile selfhost up` with open-weight Gemma 4, ShieldGemma, and WSO2 Identity Server 7.0.

---

## 2. Pre-Recording Setup Checklist

1. Reset a clean database and verify every service is healthy:
   ```sh
   make seed
   make health
   ```
2. Sign in as Platform Admin (`a.rajapaksha@ceylongate.gov.lk`) at `http://localhost:3000/admin/partners` and approve **Cinnamon Life** (if seeded `pending`) so the partner flow runs straight through without delay.
3. Pre-open 4 browser windows/tabs at **125% zoom** (1080p recording) so zero seconds are lost on login screens:
   - **Tab 1 (Partner App):** `http://localhost:3001/` signed in as guest **Anna Muller** (`anna@example.de`), plus a tab ready at `http://localhost:3001/fleet/rides`.
   - **Tab 2 (Citizen App):** `http://localhost:3000/citizen/assistant` signed in as **Nimal Perera** (`nimal@ceylongate.demo`, Sinhala).
   - **Tab 3 (Officer Apps):**
     - `http://localhost:3000/staff/workbench` signed in as **R. Jayasinghe** (`r.jayasinghe@immigration.gov.lk`).
     - `http://localhost:3000/staff/updates` and `http://localhost:3000/staff/assist` signed in as **K. Perera** (`k.perera@wildlife.gov.lk`).
   - **Tab 4 (Governance & Metrics):** `http://localhost:3000/partner` (`s.demel@cinnamon.demo`), `http://localhost:3000/admin/oversight` (`d.silva@ceylongate.gov.lk`), and `http://localhost:3000/impact`.

---

## 3. Second-by-Second Script (`0:00 - 2:50`)

### Scene 1 (`0:00 - 0:20`) - The Thesis: Dual ROI & Open-Source Sovereignty

- **On screen:** Show **Diagram 1** from [diagrams.md](diagrams.md) (or a clean title slide over the running apps).
- **Spoken narration:**
  > "Growing countries like Sri Lanka need digitalisation with both immediate and long-term ROI. CeylonGate centralizes Sri Lankan government services behind one consent-enforced gateway for the agentic era: **MCP** acts like a vending machine for instant bookings, and **A2A** acts like an office clerk for complex approvals. Licensed businesses pay metered fees to build seamless hybrid services - like ride-hailing combining road and rail, or our Cinnamon hotel and fleet demo - funding free, multilingual public services for citizens. Better yet, it is designed open-source and self-hosted by default using Gemma 4, ShieldGemma, and WSO2 Identity Server 7.0."

### Scene 2 (`0:20 - 1:05`) - Hybrid Partner Flow: Cinnamon Life + MCP + A2A + Live Fleet

- **On screen:** Switch to **Tab 1** (`http://localhost:3001/`).
- **Actions:**
  1. Type/click Anna's 3-day trip request (Colombo arrival, Kandy-to-Ella train, Yala safari, ETA) and submit.
  2. Briefly hover the **Protocol Trace** showing `railways.search_trains` and `wildlife.search_slots` (MCP).
  3. Click the **CeylonGate Consent** link (`/consent/:requestId`). Point out that Cinnamon gets opaque **traveller tokens** — raw passport numbers stay sealed in the gateway. Click **Approve**.
  4. Back on Cinnamon, click **Complete bookings**.
  5. Show the confirmed hotel booking, Railways PNR, Wildlife permit, the **A2A Immigration ETA task**, and click `http://localhost:3001/fleet/rides` to show Cinnamon's **own vehicle fleet transfer** automatically scheduled to match the train departure.
  6. Flash `http://localhost:3000/partner` for 4 seconds to show metered LKR partner fees recorded on the gateway.
- **Spoken narration:**
  > "Here is Cinnamon Life, a completely separate partner app with zero government secrets. From one guest request, Cinnamon plans a room, a Kandy-to-Ella train, a Yala safari, and an ETA. On CeylonGate's consent page, Anna approves exact scopes; her passport stays sealed behind opaque tokens. Cinnamon executes Railways and Wildlife instantly over MCP, automatically schedules its own station vehicle pickup timed to the train, and submits the ETA over A2A - while every partner call meters LKR revenue back to the government."

### Scene 3 (`1:05 - 1:45`) - Multilingual Citizen AI, Assisted Counter & Privacy

- **On screen:** Switch to **Tab 2** (`http://localhost:3000/citizen/assistant`, Nimal Perera).
- **Actions:**
  1. Send a Sinhala or Singlish request (for example, booking a Yala morning safari or train seats for Nimal and saved companion Kumari).
  2. Point out the Sinhala reply, its "Checked" line (what it was read from, and that the answer was checked) and the **sealed Confirm card** (never executes a write without an explicit tap, `0 LKR` fee, protected by the `30%` citizen reserve). Click **Confirm**.
  3. Switch to `http://localhost:3000/staff/assist` (**Assist a Citizen** counter mode) for 8 seconds: show large-text counter mode, SMS OTP / NIC check, and printable receipt support for non-digital citizens.
  4. Flash `http://localhost:3000/citizen/privacy` for 5 seconds showing **Who used your data**, **Download my data (JSON)**, consent withdrawal, and **Delete chats and memory**.
- **Spoken narration:**
  > "Citizens use the exact same gateway at zero fee, protected by a 30% citizen quota reserve. Nimal chats in Sinhala; PII Vault masks NICs and phone numbers before Gemma 4 sees them, our ADK workflow checks every figure against what the services returned, and writes wait for a one-tap Confirm. For elders or citizens without smartphones, counter officers open Assist a Citizen with OTP verification, large text, and printed receipts - and every citizen controls their data under Sri Lanka's PDPA on their privacy page."

### Scene 4 (`1:45 - 2:25`) - Officer AI Workbench & Closed-Loop Disruption

- **On screen:** Switch to **Tab 3**.
- **Actions:**
  1. On `/staff/workbench` (`r.jayasinghe@immigration.gov.lk`), open Anna's flagged ETA case. Point out the **Gemma 4 CaseBrief** (rules decide flags, AI advises, disagreeing requires a written note) and click **Approve** (issuing a signed ES256 JWS outcome).
  2. Switch to `/staff/updates` (`k.perera@wildlife.gov.lk`, ADK `Workflow` chat). Type a Yala block closure for the booked date (for example, `Close Yala Block 1 today due to heavy rain`).
  3. Show the grounded draft listing the **live affected citizen and partner booking count**, then click **Confirm**.
  4. Immediately cut to:
     - **Tab 2 (`/citizen/assistant`):** show the proactive one-tap **Move block / Request refund** choices pushed into Nimal's chat.
     - **Tab 1 (`localhost:3001` & `/fleet/feed`):** show Cinnamon's booking notice and live SSE fleet feed updated automatically.
- **Spoken narration:**
  > "On the officer side, rules decide and AI advises. Immigration sees a Gemma 4 brief for flagged ETAs and issues a signed ES256 credential on approval. Meanwhile, a wildlife warden types a block closure in our ADK Workflow assistant, verifies the exact affected booking count, and publishes. Instantly, one outbox event pushes one-tap reschedule or refund choices to Nimal's chat, notifies any assisting counter officer, and triggers Cinnamon's signed webhook and fleet feed."

### Scene 5 (`2:25 - 2:50`) - Audit Chain, Public Impact & Open-Source Sovereign Closing

- **On screen:** Switch to **Tab 4**.
- **Actions:**
  1. On `/admin/oversight` (`d.silva@ceylongate.gov.lk`), click **Verify Audit Chain** to show `SHA-256` hash-chain integrity and partner revenue totals.
  2. Switch to `http://localhost:3000/impact` showing privacy-suppressed public metrics (office trips avoided, median time-to-decision, Sinhala/Tamil share).
  3. End on a terminal or slide showing `docker compose --profile selfhost up` (`AI_STACK=self_hosted`).
- **Spoken narration:**
  > "Auditors verify the entire SHA-256 audit hash chain with one click, and citizens see real office trips avoided on the public impact page. CeylonGate defaults to an open-source, self-hosted sovereign stack - Gemma 4, ShieldGemma, Whisper, eSpeak NG, and WSO2 Identity Server 7.0 - so citizen data never crosses borders under Sri Lanka's PDPA. One governed gateway, built for Sri Lanka's agentic era."

---

## 4. Recording & Editing Tips

- **Trim LLM loading waits:** If a model turn takes 4-6 seconds, speed up only the spinner frames (`1.5x-2x`) or make a clean jump cut so the full video finishes around `2:45-2:50`.
- **Keep raw IDs visible only in the UI where expected:** Highlight the moment `consent_url` issues `traveller_tokens` instead of passports, and highlight `Verify Audit Chain` turning green.
- **Audio clarity:** Record narration separately or in a quiet room after capturing the clean screen flow so your pacing stays relaxed and easy for judges to follow.
