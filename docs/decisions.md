# Decisions

Short records of choices that differ from a SHOULD in the implementation guide, or fill a gap in it.

## D1. Service package names

The guide shows every service with an `app/` package. In one uv workspace all services install into one environment, so identical `app` packages would collide. Each service uses a distinct import name instead: `cg_gateway`, `cg_sandboxes`, `cg_sovereign`, `cg_portal`, `cg_hotel`. Folder names follow the guide (`services/gateway`, …).

## D2. Web app location and stack

The guide places one web app at `web/`. The repository keeps two apps under `apps/`, split at the government boundary: `apps/ceylongate` (all government portals) and `apps/cinnamon-concierge` (the partner). Both use React, Vite, TypeScript, Tailwind, TanStack Query and stock shadcn/ui (`base-lyra`).

## D3. Staff roles come from the portal database

WSO2 proves who the staff member is. Role, department and office are read from `portal.staff` by the token's email, so admins manage roles in the Staff and roles screen without touching WSO2 claims.

## D4. Government web sign-in uses WSO2 app-native authentication

The government sign-in page talks to `/oauth2/authorize` (`response_mode=direct`) and `/oauth2/authn` with PKCE, rendering each step WSO2 returns. The hotel app keeps the WSO2-hosted page, because WSO2 advises app-native authentication only for an organisation's own applications.

## D5. Schema creation before Alembic

Each service creates its own schema with SQLAlchemy `create_all` at start-up while the data model settles. Alembic environments are added per service before the cloud deployment milestone. Tests run on SQLite with a schema translate map.

## D6. Local auth provider for backend development

Backend work and tests use `AUTH_PROVIDER=local` (HS256 tokens from `scripts/dev_tokens.py` with the same claims as WSO2). `AUTH_PROVIDER=wso2` is a configuration switch only.
