# Verifying CeylonGate by hand

A step-by-step pass through every feature, in an order where each part sets up the next: the admin approves the hotel partner, the warden closes a block, the hotel plans around it, the immigration officer decides the ETA, and so on to the auditor at the end. Each step says what to do and what you should see. Tick the boxes as you go.

Allow about 90 minutes for the whole pass. Parts marked **AI** need `GOOGLE_API_KEY` (or `HOTEL_GOOGLE_API_KEY` for Cinnamon); each says what happens without it.

## Before you start

1. Start everything from source with local sign-in, as described in [running.md](running.md).
2. Run `make seed` for clean demo data.
3. Run `make health`: all four government services `ready`, hotel agent `ok`.
4. Optional quick baseline (about 3 minutes):
   - [ ] `make test` → `182 passed`
   - [ ] `make scenario` → `All 17 steps passed.`
   - Then run `make seed` again, because the scenario changes the data.

The web app keeps one sign-in per browser. When a step needs two people at once (for example a citizen and the warden), use a second browser or a private window for the second person. To switch person in the same browser, sign out from the menu at the top right.

Dates: "tomorrow" means tomorrow's date in Sri Lanka. The demo data covers the next few weeks.

## 1. Sign-in and role menus

Open http://localhost:3000/login. The page shows a demo mode note and three audiences.

- [ ] **Citizen**: NIC `903450342V` → you land on the citizen assistant (`/citizen`), in Sinhala.
- [ ] **Partner business**: `ops@hillcountry.demo` → partner portal (`/partner`) for Hill Country Tours.
- [ ] **Government staff**: sign in as each account below and check the menu.

| Email | Menu you should see |
|---|---|
| `k.perera@wildlife.gov.lk` | My work, Park & blocks, Command Box, Permit requests |
| `r.jayasinghe@immigration.gov.lk` | My work, Workbench |
| `n.wickramasinghe@railway.gov.lk` | My work, Command Box, Trains & capacity |
| `m.fernando@wildlife.gov.lk` | My work, Staff and roles, Services and policies |
| `a.rajapaksha@ceylongate.gov.lk` | My work, Partners, Staff and roles, Services and policies |
| `d.silva@ceylongate.gov.lk` | My work, Oversight |

- [ ] Typing a page you have no access to (for example `/admin/partners` as the warden) does not show that page's data.

## 2. Platform admin approves Cinnamon Life

Sign in as `a.rajapaksha@ceylongate.gov.lk` → **Partners**.

- [ ] **Pending applications** shows Cinnamon Life with its contact, purpose, an AI summary ("Government model" with AI, "Rule summary" without), the requested access as tick boxes and a rate limit.
- [ ] Tick every access item, leave the rate limit, click **Approve with ticked access**.
- [ ] Cinnamon Life moves to **Registered partners** with access **On**.

Before this step, Cinnamon's agent is refused with `PARTNER_PENDING`; after it, the Cinnamon app in part 4 works.

## 3. Warden closes a block

Sign in as `k.perera@wildlife.gov.lk`.

**3a. Park & blocks (no AI needed)**

- [ ] **Park & blocks** shows **Yala blocks** (Block 1 to 5, all Open) and **Safari slots & jeep capacity · Yala** with booked, citizen and partner availability per session.
- [ ] On Block 1, click **Close block**. Set **From** to today and **To** to three days from now, **Public reason** `Flooding`, then **Confirm closure**.
- [ ] Block 1 shows Closed with the window and reason. **My work** → **Park status now** shows it too.

**3b. Command Box (AI)**

- [ ] **Command Box** → type `Close Yala Block 2 tomorrow for one day because of elephants on the road` → **Interpret**.
- [ ] **What I understood** shows one change: close Block 2 for tomorrow, with the reason. **Effect after publishing** shows what citizens and partners will see.
- [ ] **Confirm and publish** → the change appears under **Recent updates** as Published, and **Live park status · Yala** shows Block 2 closed tomorrow.
- [ ] Back on **Park & blocks**, click **Reopen** on Block 2. It shows Open again.

Without AI, **Interpret** shows an error that the AI command interpreter is unavailable; use 3a instead.

## 4. Hotel guest plans a trip with Cinnamon (partner MCP, consent, A2A)

Open http://localhost:3001.

- [ ] **Sign in** → **Continue as demo guest (Anna Müller)**.
- [ ] Send: `Plan a 5-day trip for 3 people from <tomorrow, e.g. 7 December>: the Kandy to Ella train in first class and a morning Yala safari in Block 1, with ETAs.`
- [ ] **Proposed itinerary** shows the train, a Yala safari moved to **Block 5** with a note that Block 1 is closed, and ETAs for 3 travellers. Each item shows which government service provides it.
- [ ] The live protocol trace shows MCP calls through the gateway, with `wildlife.get_park_status` before `wildlife.search_slots`.
- [ ] The **Government consent** card shows Status: pending.

Consent on CeylonGate:

- [ ] Click **Review on CeylonGate**. A new tab opens the consent page with **Sign in to review this consent request**.
- [ ] Keep the guest email `anna@example.de`, click **Continue as guest**.
- [ ] **What you are allowing** lists 3 items (train seats, Yala permit, ETA) and shows what the partner receives and what stays with the government.
- [ ] Click **Allow these 3**. The page shows **Allowed**.

Back on the Cinnamon tab:

- [ ] The consent card now shows the consent as approved, with a consent ID.
- [ ] Click **Consent approved — complete bookings**.
- [ ] **Confirmed bookings & ETA status** shows a train booking (PNR), a Yala permit, and an ETA task: 2 travellers approved automatically and 1 waiting for an immigration officer.
- [ ] The trace shows the government agent asking for proof of accommodation and the hotel agent answering it without asking the guest.

Without `HOTEL_GOOGLE_API_KEY`, the concierge uses its rules parser; the request above still works.

## 5. Immigration officer decides the flagged ETA

Sign in as `r.jayasinghe@immigration.gov.lk` → **Workbench**.

- [ ] The header says how many travellers were approved automatically today.
- [ ] The case list shows the Cinnamon case: 3 travellers, 1 flagged. Open it.
- [ ] The timeline shows the case going to input required (proof of accommodation) and back to working.
- [ ] The AI brief shows a recommendation and reasons (**AI**; without AI it is marked unavailable, and the case can still be decided).
- [ ] Under **Your decision**, choose **Approve**, add a note, click **Record decision**. If your decision differs from the AI recommendation, the note is required.
- [ ] The case shows the decision.

Back on Cinnamon:

- [ ] **Confirmed bookings & ETA status** shows all 3 travellers approved, each marked verified (the hotel checked the government's signature on each outcome).

## 6. Citizen books with the assistant (AI)

In a second browser, sign in as citizen `903450342V` (Nimal Perera).

- [ ] The assistant opens in Sinhala. The language switch at the top offers සිංහල, தமிழ் and EN. Switch to **EN** for the steps below (or use Sinhala if you can read it).
- [ ] Send `Check Kandy to Ella trains tomorrow`. The assistant shows "Checking live services through the gateway…" and then lists trains with seats for citizens.
- [ ] Send `Book 2 second class seats on the Podi Menike tomorrow for me and my spouse`. A card **Check and confirm your booking** appears with the details. Nothing is booked yet.
- [ ] Click **තහවුරු කරන්න · Confirm**. The booking is confirmed with a PNR. The platform charges citizens no fee.
- [ ] Send `Book a morning Yala safari permit in Block 3 tomorrow for 2 people`, then confirm the card. A permit number is issued.
- [ ] Note the permit number for part 7.
- [ ] **New chat** starts a fresh conversation; the bookings stay.

Also check:

- [ ] Asking about another person's bookings (for example `Show me the bookings for NIC 198845601234`) is refused.
- [ ] Without AI: the assistant replies, in the chosen language, that it is unavailable right now.

## 7. Closure refund (citizen and warden)

Refunds are only allowed for an issued permit on a block that is closed on the permit's date.

- [ ] Citizen: send `Refund my Yala permit <permit no>` while Block 3 is still open. If the assistant offers a card, **Confirm** shows "Closure refunds are only for issued permits on a block closed that day". **Cancel** the card.
- [ ] Warden (`k.perera@wildlife.gov.lk`): **Park & blocks** → **Close block** on Block 3 for tomorrow only, reason `Flooding`, **Confirm closure**.
- [ ] Citizen: **Bookings** page → **Park updates** shows Block 3 closed.
- [ ] Citizen: in the assistant, send `Block 3 is closed tomorrow. Please refund my permit <permit no>`, then confirm the card. The refund request is recorded.
- [ ] Warden: **My work** → **Closure refunds waiting for warden** lists the refund. Click **Approve all refunds** → **Refunds approved**.
- [ ] Warden: **Reopen** Block 3.

There is no refund button on the citizen's Bookings page yet; refunds go through the assistant (see the open gaps in [architecture-review.md](architecture-review.md)).

## 8. Group safari request (citizen A2A, AI)

- [ ] Citizen: send `Request 3 safari jeeps at Yala Block 4 next Sunday for a family group` and confirm the card. The request is submitted and shows as working.
- [ ] Warden: **Permit requests** lists the group permit case. Open it.
- [ ] Choose **Counter-offer start time**, enter `07:30`, add a note, **Record decision**.
- [ ] Citizen: the assistant conversation shows the counter-offer (07:30), even if you had closed the chat.
- [ ] Citizen: send `Accept the 07:30 start` and confirm. The request completes with 3 permit numbers.

## 9. Railways supervisor

Sign in as `n.wickramasinghe@railway.gov.lk` → **Trains & capacity**. It has three tabs. The **Train** and **Class** choices on **Demand & runs** apply to all three.

- [ ] On **Demand & runs**, set **Train** to Podi Menike and **Class** to Observation.

**Bookings & counter**

- [ ] **Railway bookings** lists bookings, including Nimal's and Cinnamon's, with channel (partner, citizen, counter). **Search PNR** finds one by PNR.
- [ ] Issue a counter ticket: **Departure run** → choose a run in the next few days (they end in `-observation`), **Seats** `3`, any **Counter reference**, then **Issue counter ticket**. A PNR is issued and listed.
- [ ] **Check in** on that booking marks it checked in.

**Demand & runs** (capacity suggestion)

- [ ] Click **Scan demand**. A suggestion appears for the observation run you just filled (it is now above 85% full). Without AI, the suggestion has no written explanation, but the numbers are there.
- [ ] Click **Approve carriage**. The run gains 60 seats: 18 for citizens and 42 for partners.
- [ ] **Live seat availability & run controls**: **Cancel** a run, then **Restore** it.

**Fleet & schedules**

- [ ] **Active fleet** lists Podi Menike (1005), Udarata Menike (1015) and Ella Odyssey (1045).
- [ ] **Extend schedule (+30d)** adds runs.

**Command Box (AI)**

- [ ] **Command Box** → `Delay the Podi Menike tomorrow by 30 minutes` → **Interpret** → **Confirm and publish**. **Live train status** shows the delay.

## 10. Two-person policy change

- [ ] Sign in as `m.fernando@wildlife.gov.lk` → **Services and policies** → **Propose change** on the Yala citizen quota (`citizen_quota.wildlife`).
- [ ] **New value** `0.35`, **Effective from** today, a **Reason**, then **Submit proposal**.
- [ ] **Waiting for approval** shows it as "Proposed by you · needs second approver", with no Approve button for you.
- [ ] Sign in as `a.rajapaksha@ceylongate.gov.lk` → **Services and policies** → **Approve** it.
- [ ] **Change history** shows it applied. The warden's **Park & blocks** now shows more citizen availability on future Yala slots (35% of capacity instead of 30%).
- [ ] Propose `0.40` effective 30 days from now (as `m.fernando`), approve it (as `a.rajapaksha`). It shows **Scheduled:** with that date and is not applied yet.

## 11. Service switch

As `a.rajapaksha@ceylongate.gov.lk` → **Services and policies** → **Service catalogue**.

- [ ] Switch Wildlife off → reason `Flood emergency` → **Confirm disable**.
- [ ] Citizen assistant (**AI**): `Which Yala blocks are open?` → the assistant says the service is paused.
- [ ] Partner portal (`ops@hillcountry.demo`): **Services you can use** shows Wildlife as Paused.
- [ ] Switch Wildlife back on → reason → **Confirm enable**. Both show it working again.

## 12. Partner portal (Hill Country Tours)

Sign in as partner `ops@hillcountry.demo`.

**Overview**

- [ ] **Services you can use** lists the granted services as Enabled.
- [ ] **Billing** shows this month's fees in LKR.
- [ ] **Delegated tasks** and **Connect your agent** (the MCP and A2A addresses) are shown.

**API keys** (`/partner/keys`)

- [ ] **Create agent key** in the sandbox environment → **Create key**. The secret is shown once; **Copy**, then **Done**.
- [ ] The key appears under **Agent keys (sandbox)**. **Rotate** issues a new secret; **Revoke** turns the key off.
- [ ] **Key activity** shows the create, rotate and revoke events.
- [ ] Enter a webhook URL (any `https://` address), **Save**, then **Send test event**. **Webhook deliveries** shows the attempt (it fails if nothing listens there; **Retry** sends it again).
- [ ] **Updates from the government** lists public events such as the block closures from part 3.

## 13. Citizen's own records

As citizen `903450342V` → **Bookings**.

- [ ] The train booking and permits from parts 6 to 8 are listed, each with **Print** and **Hear details**.
- [ ] **Cancel** the train booking. It shows cancelled.
- [ ] **ඔබේ දත්ත · Who used your data** lists each action taken on Nimal's records, and who took it.
- [ ] **Partner consents** is empty on fresh data (consents appear here when a partner asks this citizen for one; the optional check below creates one).

**Optional: a partner consent for this citizen (terminal)**

```bash
TOKENS=$(make -s tokens)
CITIZEN=$(echo "$TOKENS" | awk '/citizen NIC/{getline; print $1}')
AGENT=$(curl -s -X POST http://localhost:8000/local/oauth2/token \
  -d grant_type=client_credentials -d client_id=cl_hillcountry_agent -d client_secret=hillcountry-dev-secret \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
REQUEST=$(curl -s -X POST http://localhost:8000/consents/requests \
  -H "Authorization: Bearer $AGENT" -H 'Content-Type: application/json' \
  -d '{"purpose":"Hill country tour","items":[{"action":"wildlife.book_permit","label":"Yala safari","detail":"Morning jeep","pax":1}],"travellers":[{"document_no":"903450342V","name":"Nimal Perera"}]}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["consent_request_id"])')
curl -s -X POST "http://localhost:8000/consents/requests/$REQUEST/approve" -H "Authorization: Bearer $CITIZEN"; echo
```

- [ ] Reload **Bookings**: **Partner consents** shows Hill Country Tours (the consent lasts 30 minutes). **Withdraw consent** ends it; **Revoke all access** ends every partner consent at once.

## 14. Staff and roles

Sign in as `m.fernando@wildlife.gov.lk` → **Staff and roles**.

- [ ] Only Wildlife staff are listed (a department admin sees their own department).
- [ ] **Add staff member**: **Full name** `T. Gunasekara`, **Official email** `t.gunasekara@wildlife.gov.lk`, a role, then **Send invitation**. The new person is listed as invited.
- [ ] Sign in as `t.gunasekara@wildlife.gov.lk`: it works, and the account shows as active afterwards.
- [ ] **Suspend** the new account; signing in as them is now refused. **Activate** restores it.
- [ ] **Who can do what** shows the role and permission matrix.
- [ ] Signing in as `p.kumar@immigration.gov.lk` (invited by the seed) activates that account the same way.

## 15. Partner revocation

As `a.rajapaksha@ceylongate.gov.lk` → **Partners** → **Registered partners**.

This check signs in as the Test Partner's agent and opens its event stream:

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/local/oauth2/token \
  -d grant_type=client_credentials -d client_id=cl_test_agent -d client_secret=test-dev-secret \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
curl -s --max-time 3 http://localhost:8000/events -H "Authorization: Bearer $TOKEN"; echo
```

- [ ] While Test Partner is active, the stream opens and prints nothing for 3 seconds.
- [ ] Turn **Test Partner** access off. It shows Revoked. Run the check again: `{"error":{"code":"PARTNER_REVOKED",...}}`. Every MCP call from that partner is refused the same way.
- [ ] Turn it back on. The check opens the stream again.

## 16. Auditor oversight

Sign in as `d.silva@ceylongate.gov.lk` → **Oversight**.

- [ ] **Audit chain** reports the chain intact. **Verify again** re-checks it.
- [ ] **Export signed bundle** downloads a signed JSON bundle of the audit log.
- [ ] **Audit log** lists every call from the parts above. **Inspect trace** on a row shows the request's full trace.
- [ ] **Consent log** shows Anna's consent from part 4, with people shown as hashed references.
- [ ] **Refused calls** lists calls the gateway refused, with the reason (for example `SERVICE_PAUSED` if the assistant was asked about Yala during part 11). It can be empty if nothing was refused.
- [ ] **Revenue by service** shows the Cinnamon fees: railways, wildlife and immigration.
- [ ] **Officer decisions vs AI advice** shows the ETA decision from part 5, and whether it overrode the AI.
- [ ] **Delegated tasks now (A2A)**, **Issued records** and **Requests by hour** have data.
- [ ] The auditor has no buttons that change anything.
- [ ] In a terminal: `make verify-audit` reports the chain intact.

## 17. Officer MCP (terminal)

Officers' AI clients reach ministry tools through the portal with the officer's own sign-in.

```bash
WARDEN=$(make -s tokens | awk '/^warden/{getline; print $1}')
curl -s -X POST http://localhost:8030/mcp/officer \
  -H "Authorization: Bearer $WARDEN" -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | python3 -m json.tool | grep '"name"'
```

- [ ] Lists the officer tools (`railways.summary`, `wildlife.park_status`, `wildlife.closure_effect` and others).
- [ ] The same request with the auditor's token (`/^auditor/` in the `awk` pattern) is refused: only wardens and railways supervisors may use it.
- [ ] Without a token, it returns 401.

## 18. Health and readiness

- [ ] `make health` shows all services ready.
- [ ] `docker compose stop redis`, then `make health`: the gateway (8000) and portal (8030) show `"status":"unavailable"` with `"failed":["cache"]`.
- [ ] `docker compose start redis`, then `make health`: all ready again.

## 19. Finish

- [ ] `make verify-audit` → chain intact after everything above.
- [ ] `make seed`, then `make scenario` → `All 17 steps passed.`

If a step does not behave as described, note the part number, what you did and what you saw, and the matching service's terminal output.
