# CeylonGate Demo Video Script (2m 30s)

Target runtime: **2 minutes 30 seconds** (hard cap: 3m 00s).

## Before Recording

1. Reset the data:
   - **Locally:** `make seed && make health`, then restart the Cinnamon agent.
   - **Hosted:** run the **Seed Demo Database** GitHub Action from a `dev/**` branch (type `seed-demo`).
2. Approve **Cinnamon Life** on `/admin/partners` as `a.rajapaksha@ceylongate.gov.lk`.
3. Open these tabs at **125% zoom**, each person in their own browser profile:
   - **Cinnamon:** `localhost:3001` (tester login).
   - **Citizen:** `localhost:3000/citizen/assistant` as `nimal@ceylongate.demo`, language Sinhala.
   - **Immigration:** `localhost:3000/staff/workbench` as `r.jayasinghe@immigration.gov.lk`.
   - **Warden:** `localhost:3000/staff/updates` as `k.perera@wildlife.gov.lk`.
   - **Auditor:** `localhost:3000/admin/oversight` as `d.silva@ceylongate.gov.lk`.
4. Rehearse once, then repeat steps 1 and 2: a rehearsal's bookings and closures change what the recording shows.

---

## Scene 1 (`0:00 - 0:20`): The Idea

- **Show:** **Diagram 0** from [diagrams.md](diagrams.md).
- **Say:**
  > "CeylonGate puts public services behind one safe gateway. MCP works like a vending machine for instant bookings, and A2A works like an office clerk for human approvals. Businesses pay small fees to build on it, which helps keep it free for citizens."

## Scene 2 (`0:20 - 1:05`): A Business Builds On It (Cinnamon)

- **Show:**
  1. Sign in with the tester login and click **Plan a trip to Sri Lanka**.
  2. Tap the chips: **Landing Sun 13 Dec, 7 days**, then **All three of us**, then **A bit of everything**.
  3. Point at **Your journey**: hotels, the Kandy-Ella train and two Yala safaris, all from live checks. **Note the Yala block number** (`N` below).
  4. Click **Hold this trip**, then **Review and approve**. On CeylonGate, show that the passports stay sealed, then click **Approve**.
  5. Back on Cinnamon, click **Complete bookings** and wait for **All booked**.
- **Say:**
  > "Cinnamon's concierge asks a few questions, then plans the trip from live train seats and park blocks. Anna approves once on CeylonGate, and her passport stays sealed. Cinnamon books over MCP, applies for her ETA over A2A, and pays a small fee for each call."

## Scene 3 (`1:05 - 1:35`): A Citizen Uses It (Nimal)

- **Show:**
  1. Ask in Sinhala (replace `N` with Anna's block):
     ```
     ලබන අඟහරුවාදා (දෙසැම්බර් 15) යාල Block N එකේ උදේ සෆාරි එකක් මට විතරක් වෙන් කරන්න.
     ```
     If the assistant asks something, answer in a word or two.
  2. Point at the Sinhala reply and its **"Checked:"** line, then press **Confirm** on the card. Scene 4 needs this booking.
- **Say:**
  > "Citizens use the same gateway for free, in Sinhala, Tamil or English. Their ID numbers are masked before any model sees them, every figure is checked against the service, and nothing happens until they press Confirm."

## Scene 4 (`1:35 - 2:30`): Officers and the Closed Loop

- **Show:**
  1. **Immigration:** open Anna's flagged ETA, show the AI brief, click **Approve**.
  2. **Warden:** type the closure, then click **Confirm and publish**:
     ```
     Close Yala Block N from today for 10 days because of flooding.
     ```
  3. **Citizen:** Nimal's chat now offers a move or a refund in one tap.
  4. **Cinnamon:** the chat shows the ETA approval and the safari closure, each from a signed webhook.
  5. **Auditor:** the **Audit chain** card reads **Verified, no breaks**.
- **Say:**
  > "Rules decide, AI advises. The officer approves from a short brief, and one closure from a warden reaches the citizen and the business at once. Every action lands in a tamper-evident audit chain, and the whole stack is built to run on government hardware with open-weight Gemma 4."

---

## Tips

- Cut or speed up model waits in editing.
- Dates assume recording on Thu 10 Dec. On another day, tap the first date chip (three days from today) and give Nimal a date within the next 9 days.
- Nimal's date must fall inside the closure: "from today for 10 days" covers up to Sat 19 Dec.
- Zoom to `125%` so the sealed passports, the "Checked:" line and the audit result are readable.
