# Web Applications & End-to-End Local Testing Guide

CeylonGate splits the UI into two standalone Next.js applications (both supporting system light/dark preferences with a theme override toggle) to reflect the Sovereign Government vs. External B2B system boundary:

- **`apps/ceylongate`** (port `3000`): Sovereign Government Platform featuring a sidebar command-center shell, live Sovereign Mesh `/health` & model telemetry, Officer Command + Live Yala & Kandy–Ella Railway inventory, Free Citizen Voice/Document Assistant with verified `tool_trace` pills, and Oversight Dashboard (PDPA audit ledger + Issued Wildlife Permits / Train Bookings + 5s auto-refresh).
- **`apps/cinnamon-concierge`** (port `3001`): External B2B Hotel Concierge travel studio with a WSO2 OAuth 2.1 + PKCE scoped consent modal, live MCP scope-readiness badge, and verified A2A/MCP `tool_trace` pills per turn.

---

## Government web app (`web/`, version 2)

`web/` is the new government web app built to the **CeylonGate Government UI** design canvas and section 13 of `CeylonGate_Implementation_Guide.md`. It replaces `apps/ceylongate` once it is wired to the APIs; for now every screen runs on seeded demo data.

| Area | Choice |
|---|---|
| Stack | React 19, Vite, TypeScript, Tailwind CSS v4, React Router (lazy routes) |
| Components | Stock shadcn/ui `base-lyra` style on Base UI (`web/src/components/ui`). Keep these files as the CLI generates them; pages compose Sidebar, Card, Item, Field, Tabs, ToggleGroup, Table, Alert, Badge and Chart (Recharts) |
| Tokens | `web/src/index.css`: radius 0, porcelain background, sage `primary`, amber `destructive` (problems only), maroon and gold `identity` strip, `chart-*` and `sidebar-*` colours |
| Fonts | Lyra's JetBrains Mono for body and headings, with Noto Sans Sinhala and Noto Sans Tamil as fallbacks, all self-hosted through Fontsource |

```bash
make dev-web   # http://localhost:5173
pnpm --dir web dlx shadcn@latest add <component>   # add more components
```

| Route | Screen |
|---|---|
| `/login` | Sign-in for citizens, staff and partners |
| `/citizen`, `/citizen/bookings` | Citizen assistant and bookings |
| `/staff`, `/staff/command`, `/staff/workbench`, `/staff/capacity` | Officer home, Command Box, Workbench, Capacity |
| `/admin/partners`, `/admin/staff`, `/admin/policies`, `/admin/oversight` | Government administration |
| `/partner`, `/partner/keys` | Partner portal |
| `/consent/:requestId` | Government-hosted consent page |

---

## 1. Environment & WSO2 Callback Requirements

Both Next.js `next.config.ts` files automatically load `NEXT_PUBLIC_*` variables from the repository root `.env` file (`loadRootPublicEnv` via `node:fs` for local dev, and Docker build-time `ARG`s in `docker-compose.yml`). Ensure the following are set in `.env`:

- `GOOGLE_API_KEY`: Gemini API key for ADK agents
- `NEXT_PUBLIC_WSO2_BASE_URL` (e.g., `https://api.asgardeo.io/t/<org_name>`)
- `NEXT_PUBLIC_WSO2_CEYLONGATE_CLIENT_ID`
- `NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID`
- `WSO2_CINNAMON_CLIENT_ID` / `WSO2_B2B_CLIENT_IDS` (so Cinnamon Concierge tokens classify as commercial B2B calls and meter LKR 50)
- `WSO2_GOV_IMMIGRATION_AGENT_ID` and `WSO2_GOV_IMMIGRATION_AGENT_SECRET` (for `gov_immigration_agent` calling `/mcp/internal/`)

In your WSO2 / Choreo Labs Console:

1. Both SPA applications must allow `http://localhost:3000/api/auth/callback` (`ceylongate-gov-portal`) and `http://localhost:3001/api/auth/callback` (`cinnamon-life-concierge`) as authorized redirect URLs, plus **Allowed Origins** `http://localhost:3000` and `http://localhost:3001` for browser PKCE token exchange CORS.
2. Public clients use PKCE (`S256`) directly from the browser (`src/lib/auth.ts`).

---

## 2. Running Locally (5 Processes)

Start Postgres first if using PostgreSQL (otherwise `gov-mcp-gateway`, `agents-gov`, and `agent-b2b` fall back to SQLite when `GOV_DATABASE_URL` / `B2B_DATABASE_URL` are unset):

```bash
make db-up
```

Run each service in a separate terminal:

```bash
make dev-gateway      # Port 8000: FastMCP + DB + Audit API
make dev-agents-gov   # Port 8001: Officer, Citizen & Immigration A2A Agents
make dev-agent-b2b    # Port 8002: Cinnamon Life Concierge Agent
make dev-ceylongate   # Port 3000: CeylonGate Sovereign Portal
make dev-cinnamon     # Port 3001: Cinnamon Life Concierge UI
```

Verify all five health endpoints:

```bash
make health
```

---

## 3. End-to-End Test Walkthrough

1. **Officer Live State Update (`http://localhost:3000` — Officer Command tab):**
   - Click **Sign In with WSO2** (or **Paste Bearer Token** with `mcp:update_park_status` and `gov:read_audit`).
   - Use **Preset: Flood Closure** (*"Close Yala Block 1 for 3 days due to flooding"*) and click **Publish Live State**.
   - Verify **Live Yala Park Status** refreshes and shows `Yala-1` as `CLOSED`.
2. **External B2B Planning & Consent (`http://localhost:3001`):**
   - Click **Grant Scoped Consent**, review the requested public MCP scopes, and click **Continue to WSO2 Consent** to sign in as a tourist.
   - Click **Load 5-Day Ella & Yala Prompt** and send.
   - The concierge delegates ETA verification (`GB9948210`) over A2A to `agents-gov`, inspects live Yala status via `/mcp/public/`, adapts around closed `Yala-1`, and coordinates bookings.
3. **Free Multilingual Citizen Assistant (`http://localhost:3000` — Citizen Assistant tab):**
   - Select Sinhala (`si-LK`), Tamil (`ta-LK`), or English (`en-US`), optionally speak via the browser **Speak (Mic)** button or upload a document image, and send.
4. **PDPA Audit & Revenue Metering (`http://localhost:3000` — Oversight Dashboard tab):**
   - Click **Refresh Audit** to inspect total calls, commercial vs. free calls, denied calls, metered LKR revenue, and per-call `sub` / `act.sub` entries.
