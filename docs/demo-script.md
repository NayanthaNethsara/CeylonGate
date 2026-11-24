# 3-Minute Demo Walkthrough Script

Use this sequence when recording the DevFest Sri Lanka 2026 submission video or walking testers through CeylonGate.

## Pre-Demo Reset (Optional)

Ensure `Yala-1`, `Yala-2`, and `Yala-5` start `OPEN` (via the **Reopen Yala-1** preset on Officer Command) and sign in on both portals (`:3000` and `:3001`).

## Act 1: Zero-IT Sovereign State Publishing (0:00 - 0:45)

1. Open **CeylonGate** (`http://localhost:3000`) on **Officer Command**.
2. Point out all 3 Yala blocks (`Yala-1`, `Yala-2`, `Yala-5`) currently `OPEN`.
3. Select **Flood Closure: Yala-1** (`"Close Yala Block 1 for 3 days due to flooding"`) and click **Publish Live State**.
4. Show `Yala-1` immediately flip to `CLOSED` with reason and officer attribution.

## Act 2: Adaptive B2B Concierge with Hybrid A2A + MCP (0:45 - 1:50)

1. Switch to **Cinnamon Life Concierge** (`http://localhost:3001`), an external partner outside the government boundary.
2. Show the **Approve Scoped Government Access** consent dialog listing only the 4 public scopes and noting LKR 50 commercial metering (click Cancel or verify active consented session).
3. Click **Load 5-Day Demo** (`"Plan my 5-day Ella and Yala trip, check visa GB9948210, check live Yala status, and book trains and safari permit."`) and send.
4. Highlight what happened live:
   - Cinnamon Concierge queried Sovereign **Gov Immigration A2A** (`agents-gov`) for passport `GB9948210` without ever seeing internal immigration tables.
   - It read live MCP resource `gov://wildlife/yala/status`, detected `Yala-1` is `CLOSED` due to flooding, automatically pivoted to an open block (`Yala-2` or `Yala-5`), and booked both train seat (mock PNR `SLR-...`) and wildlife permit (`DWC-...`).

## Act 3: Free Multilingual Citizen Service (1:50 - 2:25)

1. Switch back to **CeylonGate** (`http://localhost:3000`) -> **Citizen Assistant** (`Free Citizen Tier LKR 0`).
2. Click the **Sinhala** or **Tamil** starter prompt (or use **Speak** / **Attach Photo** with a sample Grama Niladhari document image) and send.
3. Show the assistant responding in the citizen's language with live park/train guidance at zero cost.

## Act 4: PDPA Oversight, Metering & Sovereignty (2:25 - 3:00)

1. Open **Oversight Dashboard** (`http://localhost:3000`) and enable **Auto-Refresh 5s** (or click **Refresh Audit**).
2. Walk through the KPI cards and `pdpa_audit_logs` table:
   - Citizen and internal gov actions billed at **LKR 0**.
   - Cinnamon Concierge commercial writes (`book_train_seat`, `issue_wildlife_permit`) metered at **LKR 50** each, recording both `sub` (human) and `act.sub` / `b2b-client:...` (partner agent).
   - Emphasize that the sovereign model can switch between Gemini API and self-hosted Gemma via `.env` (`GOV_LLM_PROVIDER=openai_compatible`).
