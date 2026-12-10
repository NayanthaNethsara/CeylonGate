# CeylonGate Demo Video Script (2m 35s)

Target runtime: **2 minutes 35 seconds** (hard cap: 3m 00s).

## Quick Setup Before Recording

1. Reset a clean state and verify services:
   - **Locally:** `make seed && make health`, then restart the Cinnamon agent (it keeps trips in memory).
   - **Hosted demo:** deploy first (push to a `dev/**` branch), then run the **Seed Demo Database** GitHub Action from that branch and type `seed-demo`. It stops the services, migrates, flushes Redis, reseeds every government database, clears Cinnamon's saved trips and rides, and fails if a service does not come back ready.
   - Both load a small baseline of earlier demo activity for `/impact`, so its figures clear the privacy threshold of 5. Present it as demo data, not pilot results.
2. Approve **Cinnamon Life** once as Platform Admin (`a.rajapaksha@ceylongate.gov.lk`) on `/admin/partners`.
3. Pre-open 4 browser tabs at **125% zoom** (1080p):
   - **Tab 1 (Partner):** `http://localhost:3001/` (`anna@example.de`) + `http://localhost:3001/fleet/rides`.
   - **Tab 2 (Citizen):** `http://localhost:3000/citizen/assistant` (`nimal@ceylongate.demo`, Sinhala).
   - **Tab 3 (Staff):** `http://localhost:3000/staff/workbench` (`r.jayasinghe@immigration.gov.lk`), `/staff/updates`, and `/staff/assist` (`k.perera@wildlife.gov.lk`).
   - **Tab 4 (Governance):** `http://localhost:3000/partner` (`s.demel@cinnamon.demo`), `http://localhost:3000/admin/oversight` (`d.silva@ceylongate.gov.lk`), and `http://localhost:3000/impact`.

---

## Recording Flow (`0:00 - 2:35`)

### Scene 1 (`0:00 - 0:20`) - The Idea (Diagram 0)

- **Show:** **Diagram 0** from [diagrams.md](diagrams.md).
- **Say:**
  > "Saving citizens' time is the goal of digital government, yet tight budgets make platforms hard to sustain. CeylonGate puts public services behind one safe gateway: **MCP** works like a vending machine for instant bookings, and **A2A** works like an office clerk for human approvals. Licensed businesses pay small fees to build seamless services, helping fund free access for every citizen."

### Scene 2 (`0:20 - 1:05`) - Business Growth: Cinnamon Life (`localhost:3001`)

- **Show:**
  1. On Cinnamon's own login page, sign in with the tester login (`HOTEL_DEMO_USERNAME` / `HOTEL_DEMO_PASSWORD`; `ceylongate-demo` / `ceylongate-demo` locally), then click **Plan a trip to Sri Lanka**.
  2. Answer with the chips: the concierge asks for dates (first chip, **Landing <today + 3 days>, 7 days**, inside the 21-day sale window), then the party (**All three of us**), then interests (**A bit of everything**).
  3. Point at **Your journey**: four Cinnamon hotels, the Kandy-Ella train, two Yala safaris, Cinnamon drivers at every station, an ETA and a cost estimate. All of it comes from live CeylonGate checks. Note which Yala block the safaris use: Scene 4 closes that block.
  4. Click **Hold this trip**, then **Review and approve**. On CeylonGate (`/consent/:id`), show that raw passports stay sealed behind opaque tokens, then click **Approve**.
  5. Back on Cinnamon, the chat has already posted "You approved the request on CeylonGate". Click **Complete bookings**. Booking runs in the background while the chat stays open, then **All booked** lands.
  6. Open `/fleet/rides`: rides are **Planned**, not booked weeks ahead. The fleet agent confirms a driver about 36 hours before each pickup.
  7. Flash `/partner` (4s) showing metered LKR fees.
- **Say:**
  > "Cinnamon Life runs separately with zero government secrets. Its concierge asks a few questions, then plans the trip on an ADK workflow from live train seats and Yala blocks. Anna approves once on CeylonGate while her passport stays sealed. Cinnamon books rail and wildlife over MCP and submits her ETA over A2A, paying metered LKR fees back to the state. Its drivers are confirmed only near the day."

### Scene 3 (`1:05 - 1:45`) - Citizens & Counter Inclusion (`/citizen/assistant`)

- **Show:**
  1. As Nimal, ask in Sinhala or Singlish for a Yala safari in the same block as Anna's safaris, on a date inside the closure you will publish in Scene 4. Point out the Sinhala reply, its **"Checked:"** verification line, and the **0 LKR Confirm card** (30% citizen reserve), then click **Confirm**. Without this booking, Nimal gets no recovery choices in Scene 4.
  2. Flash `/staff/assist` (6s: **Assist a Citizen** counter mode with OTP/NIC check, large text, printed receipt) and `/citizen/privacy` (4s: data log, JSON export, delete memory).
- **Say:**
  > "Citizens use the exact same gateway at zero fee with a 30% protected quota. PII Vault masks NICs and phones before any model sees them, our ADK workflow checks every figure against service results, and writes wait for a one-tap Confirm. For non-digital citizens, staff run Assist a Citizen at counters with OTP checks and strict privacy walls."

### Scene 4 (`1:45 - 2:35`) - Officer AI, Closed-Loop Magic & Close

- **Show:**
  1. On `/staff/workbench`, open Anna's flagged ETA -> show the AI brief -> click **Approve**.
  2. On `/staff/updates` (as `k.perera@wildlife.gov.lk`), type a closure for that block covering Nimal's and Anna's safari dates (for example `Close Block 1 from today for 10 days, flooding`). Show the draft with the affected-booking count, then click **Confirm and publish**.
  3. Immediately show (a) Nimal's chat receiving **one-tap move/refund choices** and (b) Cinnamon's chat. The signed webhook has already posted "ETA approved for Anna Müller, Jonas Müller, Lena Müller", with each signature verified, plus the booking and fleet updates. The tab title shows the update count if Cinnamon was in the background.
  4. Flash `/admin/oversight` (the **Audit chain** card reads **Verified, no breaks**; click **Verify again**) and `/impact` (office trips avoided).
- **Say:**
  > "Rules decide, AI advises. Immigration reviews a brief and issues a signed outcome; a warden publishes one block closure, and CeylonGate immediately pushes one-tap recovery options to Nimal's chat, alerts counter staff, and updates Cinnamon's webhook and fleet. Auditors verify the SHA-256 audit chain, `/impact` counts the office trips saved, and the stack is wired to self-host on open-weight Gemma 4 and WSO2."

---

## Quick Tips

- Speed up (`1.5x-2x`) or cut LLM spinner waits so the final video stays under `2:45`.
- Zoom to `125%` so consent tokens, the "Checked:" line, and the audit chain result are clearly readable.
- Rehearse once, then reset again (`make seed` or the **Seed Demo Database** action): rehearsal bookings, closures and Cinnamon trips change what the recording shows. After a reset, approve Cinnamon Life again on `/admin/partners`.
- Record narration after capturing the clean screen clicks for relaxed pacing.
