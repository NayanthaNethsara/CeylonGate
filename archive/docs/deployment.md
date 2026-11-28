# Single-VPS Docker Compose Deployment Guide

This guide covers hosting CeylonGate + Cinnamon Concierge for external testers on a single Linux VPS (Ubuntu 24.04) with Docker Compose, paired with managed WSO2 Asgardeo and Google Gemini API.

## 1. Server Requirements

- Ubuntu 24.04 VPS with at least 2 vCPU, 4 GB RAM, 25 GB SSD
- Docker Engine + Docker Compose v2 (`docker compose version`)
- A domain name pointing 5 subdomains (or DNS A records) to the VPS public IP:
  - `ceylongate.<domain>` -> port `3000`
  - `cinnamon.<domain>` -> port `3001`
  - `gw.<domain>` -> port `8000`
  - `gov-agents.<domain>` -> port `8001`
  - `b2b-agent.<domain>` -> port `8002`

> HTTPS is strongly recommended for tester hosting because WSO2 OAuth 2.1 redirects and browser Web Speech API microphone access expect secure origins outside `localhost`.

## 2. Reverse Proxy with Automatic TLS (Caddy)

Install Caddy on the host (`sudo apt install caddy`) and configure `/etc/caddy/Caddyfile`:

```caddyfile
ceylongate.example.com {
    reverse_proxy localhost:3000
}

cinnamon.example.com {
    reverse_proxy localhost:3001
}

gw.example.com {
    reverse_proxy localhost:8000
}

gov-agents.example.com {
    reverse_proxy localhost:8001
}

b2b-agent.example.com {
    reverse_proxy localhost:8002
}
```

Reload Caddy (`sudo systemctl reload caddy`).

## 3. Configure `.env` on the VPS

Clone the repo on the VPS and copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Set the production URLs, secrets, and WSO2 values in `.env`:

```env
# Public browser-reachable URLs (baked into the web app images during build)
NEXT_PUBLIC_GOV_MCP_GATEWAY_URL=https://gw.example.com
NEXT_PUBLIC_AGENTS_GOV_URL=https://gov-agents.example.com
NEXT_PUBLIC_AGENT_B2B_URL=https://b2b-agent.example.com

# Browser CORS allowlist for the three FastAPI services
CORS_ORIGINS=https://ceylongate.example.com,https://cinnamon.example.com

# Strong database credentials for hosted Postgres volumes
GOV_POSTGRES_USER=ceylongate
GOV_POSTGRES_PASSWORD=<strong-gov-db-password>
GOV_POSTGRES_DB=ceylongate
B2B_POSTGRES_USER=cinnamon
B2B_POSTGRES_PASSWORD=<strong-b2b-db-password>
B2B_POSTGRES_DB=cinnamon_concierge

# LLM keys
GOOGLE_API_KEY=<your-gemini-api-key>
GOV_LLM_PROVIDER=gemini
GOV_LLM_MODEL=gemini-2.5-flash
B2B_LLM_PROVIDER=gemini
B2B_LLM_MODEL=gemini-2.5-flash

# WSO2 Asgardeo
WSO2_BASE_URL=https://api.asgardeo.io/t/<your_org_name>
WSO2_ISSUER=https://api.asgardeo.io/t/<your_org_name>/oauth2/token
WSO2_JWKS_URL=https://api.asgardeo.io/t/<your_org_name>/oauth2/jwks
WSO2_PUBLIC_AUDIENCE=gov-mcp-public
WSO2_INTERNAL_AUDIENCE=gov-mcp-internal

NEXT_PUBLIC_WSO2_BASE_URL=https://api.asgardeo.io/t/<your_org_name>
NEXT_PUBLIC_WSO2_CEYLONGATE_CLIENT_ID=<ceylongate-spa-client-id>
NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID=<cinnamon-spa-client-id>
WSO2_CINNAMON_CLIENT_ID=<cinnamon-spa-client-id>
WSO2_B2B_CLIENT_IDS=<cinnamon-spa-client-id>

WSO2_GOV_IMMIGRATION_AGENT_ID=<m2m-agent-client-id>
WSO2_GOV_IMMIGRATION_AGENT_SECRET=<m2m-agent-client-secret>
```

> Do not put `DATABASE_URL` inside `.env` when using Docker Compose; `docker-compose.yml` sets container-specific `DATABASE_URL` values pointing to `postgres-gov` and `postgres-b2b`.

## 4. Update WSO2 Asgardeo Console

For both SPA apps (**CeylonGate** and **Cinnamon Concierge**):

1. **Authorized Redirect URLs:** add `https://ceylongate.example.com/api/auth/callback` and `https://cinnamon.example.com/api/auth/callback`.
2. **Allowed Origins:** add `https://ceylongate.example.com` and `https://cinnamon.example.com`.
3. **Protocol -> Access Token:** verify **Token type** = `JWT` and the required audiences (`gov-mcp-public` on Cinnamon; `gov-mcp-public` and `gov-mcp-internal` on CeylonGate).
4. **API Authorization:** keep required scopes authorized with **No Policy** (for open tester sign-in) or RBAC role assignments for tester accounts.

## 5. Build, Start, and Monitor

```bash
docker compose up -d --build
docker compose ps
```

Check service logs during testing:

```bash
docker compose logs -f gov-mcp-gateway agents-gov agent-b2b
```

Verify health from the VPS:

```bash
curl -sf http://localhost:8000/health
curl -sf http://localhost:8001/health
curl -sf http://localhost:8002/health
```

After editing `.env`, rebuild frontend images (`ceylongate`, `cinnamon-concierge`) because `NEXT_PUBLIC_*` variables are embedded at image build time:

```bash
docker compose up -d --build ceylongate cinnamon-concierge
```
