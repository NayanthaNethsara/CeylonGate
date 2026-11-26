# Web Applications & End-to-End Local Testing Guide

CeylonGate has two separate web apps, one on each side of the government boundary:

| App | Port | Side | What it is |
|---|---|---|---|
| `apps/ceylongate` | `3000` | Government | One app for citizens, officers, administration, the partner portal and the government-hosted consent page. Built to the **CeylonGate Government UI** design canvas and section 13 of `CeylonGate_Implementation_Guide.md`. |
| `apps/cinnamon-concierge` | `3001` | Outside government | The demo hotel partner: guest chat with the Cinnamon Life concierge agent, scoped consent, and protocol traces. |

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

Both apps read `NEXT_PUBLIC_*` variables from the repository root `.env` (Vite `envDir` and `envPrefix`), and from Docker build args in `docker-compose.yml`. The names are unchanged from the earlier Next.js apps:

- `NEXT_PUBLIC_GOV_MCP_GATEWAY_URL`, `NEXT_PUBLIC_AGENTS_GOV_URL`: used by the government app
- `NEXT_PUBLIC_AGENT_B2B_URL`: used by the hotel app
- `NEXT_PUBLIC_WSO2_BASE_URL` (for example `https://api.asgardeo.io/t/<org_name>`)
- `NEXT_PUBLIC_WSO2_CEYLONGATE_CLIENT_ID`, `NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID`

Only variables starting with `NEXT_PUBLIC_` reach the browser bundle. Never give a secret that prefix.

If the WSO2 values are missing, the government app runs in **demo mode**: any sign-in works and screens show demo data with a "Demo data" badge.

---

## 2. Sign-in with WSO2

### Government app: our own sign-in screen (app-native authentication)

The government sign-in page is the real login form. It talks to WSO2 directly using the [app-native authentication API](https://is.docs.wso2.com/en/next/references/app-native-authentication/):

1. `POST {WSO2}/oauth2/authorize` with `response_mode=direct` and PKCE (`S256`). WSO2 returns a `flowId` and the next step.
2. The app renders whatever the step asks for: username and password, TOTP, SMS or email OTP, or a choice between options. Steps come from the application's login flow in the WSO2 console, so nothing is hard-coded.
3. Each answer is posted to `{WSO2}/oauth2/authn` until WSO2 returns an authorization code.
4. The code is exchanged at `{WSO2}/oauth2/token` with the PKCE verifier.

If app-native authentication is not enabled, the form shows the error from WSO2 and offers **Use the identity server sign-in page instead**, which falls back to the standard redirect flow.

Set up the `ceylongate-gov-portal` application in the WSO2 / Asgardeo console:

1. **Protocol** tab: allow the **Code** grant type, keep it a public client (PKCE), and set the authorized redirect URL `http://localhost:3000/api/auth/callback`.
2. **Protocol** tab: add `http://localhost:3000` to **Allowed origins** (the browser calls `/oauth2/authorize`, `/oauth2/authn` and `/oauth2/token` directly).
3. **Advanced** tab: tick **Enable app-native authentication API**, then **Update**.
4. **Login flow** tab: build the flow from options marked `#APIAuth` (for example Username & Password, then TOTP for staff). Users must already be enrolled in TOTP; app-native sign-in cannot enrol authenticators.

WSO2 recommends app-native authentication only for an organisation's own applications, which fits the government app.

### Hotel app: WSO2-hosted sign-in page

The hotel is a third party to the government identity server, so guests sign in on the WSO2-hosted page (OAuth 2.0 authorization code + PKCE), never in a hotel form. The consent dialog explains what the hotel asks for, then redirects.

Set up the `cinnamon-life-concierge` application with redirect URL `http://localhost:3001/api/auth/callback` and allowed origin `http://localhost:3001`. Do not enable app-native authentication for it.

---

## 3. Running Locally (5 Processes)

Start Postgres first if using PostgreSQL (otherwise `gov-mcp-gateway`, `agents-gov`, and `agent-b2b` fall back to SQLite when `GOV_DATABASE_URL` / `B2B_DATABASE_URL` are unset):

```bash
make db-up
```

Run each service in a separate terminal:

```bash
make dev-gateway      # Port 8000: FastMCP + DB + Audit API
make dev-agents-gov   # Port 8001: Officer, Citizen & Immigration A2A Agents
make dev-agent-b2b    # Port 8002: Cinnamon Life Concierge Agent
make dev-ceylongate   # Port 3000: Government web app
make dev-cinnamon     # Port 3001: Cinnamon Life Concierge
```

Verify all five health endpoints:

```bash
make health
```

---

## 4. What is live and what is demo data

| Screen | Live from | Demo data until endpoints exist |
|---|---|---|
| `/staff` My work | Park status (`GET /api/parks/yala`) | Task inbox, team, notices |
| `/staff/command` Command Box | Park status, publish (`POST /api/officer/publish` on `agents-gov`) | The structured interpretation preview |
| `/staff/capacity` | Seat availability (`GET /api/trains`) | Load chart and carriage suggestion |
| `/citizen` | Assistant replies (`POST /api/citizen/assist`) | The sample voice exchange and plan |
| `/admin/oversight` | Metrics, audit log, issued records (`/api/metrics`, `/api/audit`, `/api/records/bookings`) | Traffic chart, overrides, consent log |
| `/staff/workbench`, `/admin/partners`, `/admin/staff`, `/admin/policies`, `/partner`, `/partner/keys`, `/consent/:id`, `/citizen/bookings` | Nothing yet | Everything |

Cards that read live data show a **Live** or **Demo data** badge. Endpoints for the remaining screens are listed in sections 11 and 7 of the implementation guide.

---

## 5. End-to-End Test Walkthrough

1. **Officer field update (`http://localhost:3000/login`, Government staff):**
   - Sign in. Open **Command Box**, keep the flood text, click **Confirm and publish**.
   - **Live park status** refreshes and shows `Yala-1` as closed.
2. **Hotel planning and consent (`http://localhost:3001`):**
   - Click **Sign in**, review the requested scopes and continue to the government sign-in page.
   - Pick the **5-day Ella and Yala trip** prompt and send.
   - The concierge delegates ETA verification (`GB9948210`) over A2A to `agents-gov`, reads live Yala status through `/mcp/public/`, avoids the closed block and books. Open **Verified live** under the reply to see each A2A and MCP call.
3. **Citizen assistant (`http://localhost:3000/login`, Citizen):**
   - Sign in and type a request in Sinhala, Tamil or English. Replies show which services were used.
4. **Oversight (`http://localhost:3000/admin/oversight`):**
   - Signed in with `gov:read_audit`, the page shows metered revenue, partner and free calls, the latest audit entries and issued bookings and permits.
