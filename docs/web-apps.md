# Web Applications & End-to-End Local Testing Guide

CeylonGate has two separate web apps, one on each side of the government boundary:

| App | Port | Side | What it is |
|---|---|---|---|
| `apps/ceylongate` | `3000` | Government | One app for citizens, officers, administration, the partner portal and the government-hosted consent page. Built to the **CeylonGate Government UI** design canvas and section 13 of `CeylonGate_Implementation_Guide.md`. |
| `apps/cinnamon-concierge` | `3001` | Outside government | The demo hotel partner: guest chat with the Cinnamon Life concierge agent, itinerary planning, scoped consent handoff, live ETA status, and protocol traces. |

Both apps use the same stack:

| Area | Choice |
|---|---|
| Stack | React 19, Vite, TypeScript, Tailwind CSS v4, React Router, TanStack Query |
| Components | Stock shadcn/ui `base-lyra` style on Base UI (`src/components/ui`). Keep these files as the CLI generates them; add more with `pnpm dlx shadcn@latest add <component>` inside the app folder |
| Fonts | Lyra's JetBrains Mono, self-hosted through Fontsource. The government app adds Noto Sans Sinhala and Noto Sans Tamil fallbacks |
| Theme | `src/index.css`. Government: porcelain, sage `primary`, amber `destructive` (problems only), maroon and gold `identity` strip. Hotel: its own cinnamon brand, no government identity |
| Production | Static build served by nginx (`Dockerfile`, `nginx.conf`), with `/api/health` for `make health` |

---

## 1. Environment

Both apps read `NEXT_PUBLIC_*` variables from the repository root `.env` (Vite `envDir` and `envPrefix`), and from Docker build args in `docker-compose.yml`:

- `NEXT_PUBLIC_GOV_PORTAL_API_URL` (`http://localhost:8030`), `NEXT_PUBLIC_GOV_MCP_GATEWAY_URL` (`http://localhost:8000`): used by `apps/ceylongate`
- `NEXT_PUBLIC_HOTEL_AGENT_URL` (`http://localhost:8100`), `NEXT_PUBLIC_CEYLONGATE_WEB_URL` (`http://localhost:3000`): used by `apps/cinnamon-concierge`
- `NEXT_PUBLIC_WSO2_BASE_URL` (for example `https://api.asgardeo.io/t/<org_name>`)
- `NEXT_PUBLIC_WSO2_CEYLONGATE_CLIENT_ID`, `NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID`

Only variables starting with `NEXT_PUBLIC_` reach the browser bundle. Never give a secret that prefix.

When WSO2 values are unset and backends run with `AUTH_PROVIDER=local`, both apps run in **demo mode**:
- `apps/ceylongate` signs in seeded staff, citizens, and partner users via `POST /auth/demo-login`.
- `apps/cinnamon-concierge` signs in the seeded demo guest (`Anna Müller`) via `POST /api/concierge/demo-login`.

---

## 2. Sign-in with WSO2

### Government app: app-native authentication

When `NEXT_PUBLIC_WSO2_BASE_URL` and `NEXT_PUBLIC_WSO2_CEYLONGATE_CLIENT_ID` are set, the government sign-in page talks to WSO2 directly using the [app-native authentication API](https://is.docs.wso2.com/en/next/references/app-native-authentication/):

1. `POST {WSO2}/oauth2/authorize` with `response_mode=direct` and PKCE (`S256`). WSO2 returns a `flowId` and the next step.
2. The app renders whatever the step asks for: username and password, TOTP, SMS or email OTP, or a choice between options.
3. Each answer is posted to `{WSO2}/oauth2/authn` until WSO2 returns an authorization code.
4. The code is exchanged at `{WSO2}/oauth2/token` with the PKCE verifier.

If app-native authentication is not enabled, the form falls back to the standard redirect flow.

### Hotel app: WSO2-hosted sign-in page

When WSO2 is configured, guests sign in on the WSO2-hosted page (OAuth 2.0 authorization code + PKCE), never in a hotel form.

---

## 3. Running Locally (5 Backend Services + 2 Web Apps)

Start infrastructure (`postgres-gov`, `redis`) if needed, or run locally with SQLite (`make seed` populates the local databases):

```bash
make seed
```

Run each process in a separate terminal:

```bash
make dev-sandboxes    # Port 8010: Mock immigration, railways, wildlife & citizen store
make dev-gateway      # Port 8000: Policy pipeline, MCP, A2A proxy, consent API, SSE
make dev-sovereign    # Port 8020: Sovereign A2A agent, policy engine, case briefs
make dev-portal       # Port 8030: Officer, admin, auditor, and citizen portal API
make dev-hotel-agent  # Port 8100: Cinnamon Life partner agent, webhook & A2A server
make dev-ceylongate   # Port 3000: Government web app
make dev-cinnamon     # Port 3001: Cinnamon Life Concierge web app
```

Verify all five backend health endpoints:

```bash
make health
```

---

## 4. Screen Wiring

All screens in both web apps are wired to live backend endpoints:

| Screen | Backend source |
|---|---|
| `/login` & `#apply` | `POST /auth/demo-login` (or WSO2 app-native auth) & `POST /partners/applications` |
| `/staff` My work | `GET /me`, `GET /home/summary` (with team on duty), `GET /tasks`, `POST /tasks/{id}/done`, `GET /command-box/park-status`, `GET /workbench/refunds`, `POST /workbench/refunds/approve`, SSE `/events` |
| `/staff/command` Command Box (wardens for Yala blocks, railway supervisors for trains) | `POST /command-box/interpret`, `POST /command-box/{id}/confirm`, `POST /command-box/{id}/cancel`, `GET /command-box/park-status`, `GET /command-box/history` |
| `/staff/workbench` | `GET /workbench/cases`, `GET /workbench/cases/{id}`, `GET /workbench/stats`, `POST /workbench/cases/{id}/decision` (whole case or per traveller), `POST /workbench/cases/{id}/request-info` |
| `/staff/capacity` | `GET /supervisor/load`, `GET /supervisor/suggestions`, `POST /supervisor/scan`, `POST /supervisor/suggestions/{id}/approve|decline` |
| `/admin/partners` | `GET /admin/applications`, `POST /admin/applications/{id}/approve|reject`, `GET /admin/partners`, `POST /admin/partners/{id}/revoke|reinstate` |
| `/admin/staff` | `GET /admin/staff`, `GET /admin/roles`, `POST /admin/staff`, `PATCH /admin/staff/{id}` |
| `/admin/policies` | `GET /admin/policies`, `POST /admin/policies/changes`, `POST /admin/policies/changes/{id}/approve|send-back`, `GET /admin/services`, `POST /admin/services/{id}/enable|disable` |
| `/admin/oversight` | `GET /auditor/metrics`, `/auditor/audit`, `/auditor/refusals`, `/auditor/verify`, `/auditor/consents`, `/auditor/overrides`, `/auditor/tasks`, `/auditor/records` |
| `/citizen` & `/citizen/bookings` | `POST /citizen/turn`, `POST /citizen/sessions/{id}/pending/{booking}/confirm|cancel`, `GET /citizen/park-status`, `GET /citizen/bookings`, `POST /citizen/bookings/{id}/cancel`, `GET /citizen/data-log`, `GET /citizen/consents`, `POST /citizen/consents/{id}/withdraw` |
| `/partner` & `/partner/keys` | `GET /partner/me`, `/partner/usage`, `/partner/services`, `/partner/tasks`, `/partner/billing`, `/partner/credentials`, `POST /partner/credentials`, `POST /partner/credentials/{id}/rotate|revoke`, `GET|PUT /partner/webhook`, `POST /partner/webhook/test`, `GET /partner/webhook/deliveries`, `GET /partner/activity` |
| `/consent/:requestId` | `GET /consents/requests/{id}`, `POST /consents/requests/{id}/approve|deny` |
| Cinnamon Concierge (`:3001`) | `POST /api/concierge/demo-login`, `POST /api/concierge/chat`, `POST /api/concierge/sessions/{id}/execute`, `GET /api/concierge/sessions/{id}/status` |

---

## 5. End-to-End Test Walkthrough

1. **Admin onboards Cinnamon Life (`http://localhost:3000/login` -> `a.rajapaksha@ceylongate.gov.lk`):**
   - Open **Partners**, review Cinnamon Life's application, and click **Approve with ticked access**.
2. **Warden closes Yala Block 1 (`http://localhost:3000/login` -> `k.perera@wildlife.gov.lk`):**
   - Open **Command Box**, keep the flood text, click **Interpret**, review the affected permits and editable dates, and click **Confirm and publish**.
3. **Hotel planning, consent & ETA (`http://localhost:3001`):**
   - Sign in as the demo guest (`Anna Müller`), pick **5-day Ella, Yala & ETA trip**, and send.
   - The concierge reads live park status and train availability, chooses Block 5 instead of closed Block 1, holds rooms, and creates one scoped consent request.
   - Click **Review on CeylonGate** to open `/consent/{requestId}`, sign in as `anna@example.de`, and click **Allow these 3**.
   - Return to the hotel UI and click **Consent approved — complete bookings**. The hotel agent books the train and Block 5 permit via MCP, submits the ETA via A2A, and answers `proof_of_accommodation` automatically.
4. **Immigration officer decides (`http://localhost:3000/login` -> `r.jayasinghe@immigration.gov.lk`):**
   - Open **Workbench**, review the flagged traveller brief (`R2_NAME_MISMATCH`), and click **Record decision**. The hotel UI updates to `completed` with verified signed outcomes.
5. **Citizen assistant (`http://localhost:3000/login` -> Citizen `903450342V`):**
   - Ask for Kandy–Ella seats or Yala slots. The assistant prepares the booking, and nothing is booked until you press **Confirm**. View bookings and QR codes, and inspect **Who used your data**.
6. **Oversight (`http://localhost:3000/login` -> `d.silva@ceylongate.gov.lk`):**
   - Inspect revenue, hourly traffic, officer overrides, consent log, refused calls, and verify the audit hash chain.
