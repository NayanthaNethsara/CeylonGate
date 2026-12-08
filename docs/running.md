# Running CeylonGate

How to start the whole system on your machine, check that it is healthy, reset the demo data and run the automated checks. To try every feature by hand afterwards, follow [verification.md](verification.md).

There are two ways to run it:

- **From source** (recommended while developing): PostgreSQL and Redis run in Docker, and each service runs in its own terminal with live reload. Every command in [verification.md](verification.md) assumes this.
- **In Docker**: everything runs in containers with one command. See [Running in Docker](#running-in-docker).

Both use **local sign-in** by default: tokens are signed on your machine, so you can sign in as any demo account without WSO2 Asgardeo. To use Asgardeo, see [Signing in with Asgardeo](#signing-in-with-asgardeo).

## What you need

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Node 22 and [pnpm](https://pnpm.io/)
- Docker (for PostgreSQL 16 and Redis 7)
- Optional: a Google AI Studio API key for the AI features. See [AI features](#ai-features) for what works without one.

## First-time setup

From the repository root:

```bash
cp .env.example .env              # government services
cp .env.hotel.example .env.hotel  # Cinnamon demo partner (kept separate on purpose)
cp .env.ride.example .env.ride    # Uber demo partner (read-only, also kept separate)
make sync                         # Python workspace and every web app's dependencies
make infra-up                     # PostgreSQL on 5432 and Redis on 6379
make seed                         # apply every migration, then load the demo data
```

The example files work as they are for local sign-in. For the AI features, set `GOOGLE_API_KEY` in `.env` and `HOTEL_GOOGLE_API_KEY` in `.env.hotel`.

`make seed` ends with `Sandboxes, gateway, portal and sovereign agent reset to the demo seed.`

## Start the services

Open one terminal per service, in this order (each command from the repository root):

| # | Command | Port | What it is |
|---|---|---|---|
| 1 | `make dev-sandboxes` | 8010 | Ministry systems of record (Railways, Wildlife, Immigration, citizen registry) |
| 2 | `make dev-gateway` | 8000 | The governed front door: MCP tools, A2A, consent, policies, audit |
| 3 | `make dev-sovereign` | 8020 | Government A2A agent for ETA applications and group safari permits |
| 4 | `make dev-portal` | 8030 | Back end for the government web app and citizen assistant |
| 5 | `make dev-hotel-agent` | 8100 | Cinnamon Life concierge agent (demo partner) |
| 6 | `make dev-ceylongate` | 3000 | Government web app |
| 7 | `make dev-cinnamon` | 3001 | Cinnamon concierge web app |
| 8 | `make dev-ride-agent` | 8200 | Uber ride agent (demo partner, read-only MCP) |
| 9 | `make dev-uber` | 3002 | Uber rides web app |

Each Python service prints `Application startup complete.` when it is ready.

## Check that it is up

```bash
make health
```

Expected output:

```
8010 {"status":"ready","service":"sandboxes","failed":[]}
8000 {"status":"ready","service":"gateway","failed":[]}
8020 {"status":"ready","service":"sovereign-agent","failed":[]}
8030 {"status":"ready","service":"gov-portal-api","failed":[]}
8100 {"status":"ok","service":"hotel-agent"}
8200 {"status":"ok","service":"ride-agent","watching_events":true}
```

`/readyz` checks PostgreSQL (and Redis, for the gateway and portal). If a dependency is down, the line shows `"status":"unavailable"` with its name in `failed`, for example `"failed":["cache"]`. `not reachable` means the service is not running.

## Open the apps

| URL | What |
|---|---|
| http://localhost:3000 | CeylonGate: citizens, government staff, partner companies and the consent page |
| http://localhost:3001 | Cinnamon Life concierge (hotel guest) |
| http://localhost:3002 | Uber rides (rider) |
| http://localhost:8000/docs, :8030/docs, :8020/docs, :8010/docs, :8100/docs | Each service's API (Swagger UI) |

## Demo accounts

With local sign-in there are no passwords. On the CeylonGate sign-in page, pick the audience, enter the account below, and you are signed in as that person. Staff sign-in counts as multi-factor in local mode.

**Government staff** (sign-in page → Government staff → email):

| Email | Role | Menu |
|---|---|---|
| `k.perera@wildlife.gov.lk` | Warden (Wildlife) | My work, Park & blocks, Command Box, Permit requests |
| `r.jayasinghe@immigration.gov.lk` | Immigration officer | My work, Workbench |
| `n.wickramasinghe@railway.gov.lk` | Railways supervisor | My work, Command Box, Trains & capacity |
| `m.fernando@wildlife.gov.lk` | Department admin (Wildlife) | My work, Staff and roles, Services and policies |
| `s.herath@immigration.gov.lk` | Department admin (Immigration) | My work, Staff and roles, Services and policies |
| `a.rajapaksha@ceylongate.gov.lk` | Platform admin | My work, Partners, Staff and roles, Services and policies |
| `d.silva@ceylongate.gov.lk` | Auditor | My work, Oversight |

`p.kumar@immigration.gov.lk` (immigration officer) is invited: the first sign-in accepts the invitation and makes the account active.

**Citizens** (sign-in page → Citizen → NIC):

| NIC | Name | Assistant language |
|---|---|---|
| `903450342V` | Nimal Perera | Sinhala |
| `198845601234` | Kavitha Rajan | Tamil |

**Partner companies** (sign-in page → Partner business → email): `s.demel@cinnamon.demo` (Cinnamon Life), `ops@hillcountry.demo` (Hill Country Tours) and `mobility@uber.demo` (Uber Sri Lanka).

**Hotel guest** (Cinnamon app → Sign in → Continue as demo guest): Anna Müller, `anna@example.de`. The same email signs in on the CeylonGate consent page.

**Uber rider** (Uber app → Sign in as Anna): the same demo person, signed in to Uber's own app.

**Partner agents** (OAuth client credentials at `POST http://localhost:8000/local/oauth2/token`):

| Client ID | Secret | State after seeding |
|---|---|---|
| `cl_cinnamon_concierge_01` | `cinnamon-dev-secret` | Pending: refused with `PARTNER_PENDING` until a platform admin approves Cinnamon Life |
| `cl_hillcountry_agent` | `hillcountry-dev-secret` | Active |
| `cl_coastal_agent` | `coastal-dev-secret` | Active |
| `cl_test_agent` | `test-dev-secret` | Active, railways only |
| `cl_uber_rides_01` | `uber-dev-secret` | Active, read only (`railways:read`, `wildlife:read`) |

`make tokens` prints ready-made one-hour tokens for these accounts, for use with `curl`.

## AI features

| Feature | Needs | Without a key |
|---|---|---|
| Citizen assistant | `GOOGLE_API_KEY` | Replies that the assistant is unavailable, in the citizen's language |
| Command Box (natural-language field updates) | `GOOGLE_API_KEY` | `SERVICE_UNAVAILABLE`; use the buttons on Park & blocks and Trains & capacity instead |
| Officer briefs on ETA and group permit cases | `GOOGLE_API_KEY` | Cases are still decided by the rules; the brief is marked unavailable and filled in later |
| Capacity suggestion text | `GOOGLE_API_KEY` | Suggestions still appear, without the written explanation |
| Cinnamon concierge planning | `HOTEL_GOOGLE_API_KEY` in `.env.hotel` | Falls back to a rules parser that understands the demo request |

To use a self-hosted model instead, set `*_MODEL_PROVIDER=vllm` and `*_MODEL_URL` for that role in `.env`.

## Reset the demo data

```bash
make seed
```

This applies any new migrations and puts every schema back to the demo seed. You can run it while the services are running; reload the browser afterwards. Your test database and Redis db 1 are not touched.

After `git pull`, if a service refuses to start with a message about migrations, run `make migrate` (or `make seed`, which migrates first).

## Automated checks

| Command | What it checks | Needs |
|---|---|---|
| `make test` | 182 tests; every service runs in-process | `make infra-up`. Uses its own `ceylongate_test` database and Redis db 1, never your demo data |
| `make lint` | ruff, oxlint and prettier | — |
| `make build-web` | Both web apps compile | — |
| `make scenario` | 17 steps end to end over HTTP | All services running from source with local sign-in, on freshly seeded data. Works without an AI key |
| `make verify-audit` | The audit hash chain is intact | PostgreSQL |

`make scenario` changes the demo data (it approves Cinnamon Life, closes a Yala block, revokes the test partner, books seats and permits). Run `make seed` before it, and again afterwards if you want to verify things by hand from a clean start.

## Running in Docker

```bash
make up            # build and start everything in the foreground
# or, in the background:
docker compose up -d --build
```

On first start, each service's migrations run as a one-off container, and the services load the demo data into the empty database. Then:

- `docker compose ps` shows each container's health. The four government services use `/readyz`.
- `make health` from the host reaches the gateway (8000), portal (8030) and hotel agent (8100). The sandboxes (8010) and sovereign agent (8020) are internal to the Docker network, so they show `not reachable` there; that is expected.
- `make logs s=gateway` follows one service's logs; `make rebuild s=gateway` rebuilds and restarts one service.
- `make down` stops everything; `make clean-build` also deletes the database volume and starts again with fresh data.
- `make seed` from the host also works (PostgreSQL and Redis are published on 5432 and 6379).

Docker reads the same `.env` and `.env.hotel`. The web apps' `NEXT_PUBLIC_*` values are baked in at build time, so rebuild the web app containers after changing them.

`make scenario` does not work against Docker, because it calls the sovereign agent directly. Run the services from source for that.

## Signing in with Asgardeo

Local sign-in is for development. For the real demo, every user signs in through WSO2 Asgardeo:

1. In `.env`: `AUTH_PROVIDER=wso2`, the three `WSO2_*` URLs for your organisation, `WSO2_CEYLONGATE_CLIENT_ID`, `WSO2_STAFF_CLIENT_ID` and `WSO2_CINNAMON_CLIENT_ID` set to the Asgardeo application client IDs, `STAFF_MFA_REQUIRED=true`, and `HOTEL_AGENT_ID` set to Cinnamon's agent ID.
2. In `.env`, for the web apps: `NEXT_PUBLIC_WSO2_BASE_URL` and the three `NEXT_PUBLIC_WSO2_*_CLIENT_ID` values (the same client IDs).
3. In `.env.hotel`: `HOTEL_AUTH_PROVIDER=wso2`, `HOTEL_WSO2_BASE_URL`, `HOTEL_AGENT_ID` and `HOTEL_AGENT_SECRET`, and `HOTEL_WEB_CLIENT_ID` (the same value as `WSO2_CINNAMON_CLIENT_ID`).
4. Restart every service and both web apps.

The sign-in pages then send users to Asgardeo, and `/auth/demo-login` is switched off. Each person needs an Asgardeo account; staff need a second factor enrolled. The team's demo accounts and their password are kept in `docs/demo-users.md`, which is not committed.

### Local sign-in with an Asgardeo `.env`

If your `.env` is set up for Asgardeo and you want local sign-in for one session (for example to run `make scenario`), override the values in each terminal instead of editing the files:

```bash
# Python services (paste in each terminal before make dev-*)
export AUTH_PROVIDER=local STAFF_MFA_REQUIRED=false WSO2_STAFF_CLIENT_ID=
export WSO2_CEYLONGATE_CLIENT_ID=ceylongate-web WSO2_CINNAMON_CLIENT_ID=cinnamon-web
export HOTEL_CLIENT_ID=cl_cinnamon_concierge_01 HOTEL_AGENT_ID=
export HOTEL_AUTH_PROVIDER=local HOTEL_CLIENT_SECRET=cinnamon-dev-secret HOTEL_AGENT_SECRET=
export HOTEL_WEB_CLIENT_ID=cinnamon-web
export HOTEL_LOCAL_JWT_SECRET=$(grep -E '^LOCAL_JWT_SECRET=' .env | cut -d= -f2-)

# Web apps (in the terminals for make dev-ceylongate and make dev-cinnamon)
export NEXT_PUBLIC_WSO2_CEYLONGATE_CLIENT_ID= NEXT_PUBLIC_WSO2_STAFF_CLIENT_ID=
export NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID=
```

Environment variables take precedence over the `.env` files for both the services and Vite. Run `make seed` afterwards: the seed stores Cinnamon's client ID, which differs between the two modes.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| A service exits at start-up saying the database is not at the latest migration | Run `make migrate` |
| `make health` shows `"failed":["database"]` or `["cache"]` | PostgreSQL or Redis is not running: `make infra-up` |
| The sign-in page has no demo sign-in, or `/auth/demo-login` returns 404 | Not in local sign-in. Check `AUTH_PROVIDER=local` in `.env` (or the overrides above) and blank `NEXT_PUBLIC_WSO2_*_CLIENT_ID` |
| "The identity server is not configured" when signing in | Asgardeo sign-in is half set up: the base URL is real but this audience has no client ID. Fill in every `NEXT_PUBLIC_WSO2_*_CLIENT_ID`, or blank them all for local sign-in |
| Staff sign-in refused in local mode | `WSO2_STAFF_CLIENT_ID` is set, so staff tokens must come from the staff app. Leave it empty for local sign-in |
| Cinnamon says the partner is pending, or calls fail with `PARTNER_PENDING` | Expected on fresh data. Sign in as `a.rajapaksha@ceylongate.gov.lk` → Partners → approve Cinnamon Life |
| Cinnamon guest sign-in or token exchange refused | `WSO2_CINNAMON_CLIENT_ID` in `.env` must equal `HOTEL_WEB_CLIENT_ID` in `.env.hotel`, and `HOTEL_LOCAL_JWT_SECRET` must equal `LOCAL_JWT_SECRET` |
| Citizen assistant says it is unavailable, or Command Box returns `SERVICE_UNAVAILABLE` | No `GOOGLE_API_KEY`, or the model is unreachable. See [AI features](#ai-features) |
| A port is already in use | The Docker app containers are still running: `make down`, then `make infra-up` |
| `make scenario` fails at step 1 | The data is not fresh (Cinnamon already approved). Run `make seed` and try again |
