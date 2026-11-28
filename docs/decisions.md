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

## D7. Hotel agent plans with code, the model reads and writes

The guide describes the hotel agent as an ADK agent with tools. The planner instead lets the partner model do two things: read the guest's message into a `TripRequest` (with a rule-based fallback), and word the reply. Choosing the train and the Yala block from live MCP data is plain code. This keeps "never book a closed block" and "read status before planning" true on every run, including without a model key. Step 3 of the scenario calls this planner.

## D8. Sovereign agent: `a2a-sdk` handler, no ADK agent

This settles open decision 23. The A2A server is the `a2a-sdk` request handler calling the case store and the policy engine directly. Outcomes are decided by rules, and the only model call is the structured case brief, so an ADK agent with five tools would add a loop without deciding anything.

## D9. Government questions to partners use `input-required`

Questions to the partner, such as proof of accommodation, are sent as an `input-required` status with a structured data part on the same task (section 10.4). The partner answers with `message/send` on that task. The separate `/internal/a2a/outbound` route (sections 7.2 and 7.9) is not built because it would duplicate this path. The hotel's `answer_government_query` A2A server and Agent Card stay in place for section 12.2 and are verified with gateway signatures.

## D10. Officer inbox is built from the source records

`GET /tasks` builds the inbox each time from cases, suggestions, policy changes, applications, refunds and closures, so it cannot drift from them. `portal.tasks` stores only manual completions (`POST /tasks/{id}/done`), for items such as closure reminders that no tool action resolves. `task.done` is published; there is no `task.created` event, because staff views already refresh on the source events.

## D11. Agent card advertises `streaming: false`

The gateway proxies A2A as JSON-RPC request and response and does not relay streams, so the card does not claim streaming. Live updates reach partners as signed push notifications.

## D12. Sandbox environment

Partner calls choose an environment with `X-CG-Environment` (`production` by default). A key used in the other environment is refused with `WRONG_ENVIRONMENT`. In the sandbox environment, read tools use the normal data, while bookings and cancellations are simulated (`TEST-` references) and never billed. Delegated A2A tasks run in production only.

## D13. Quota policy reaches the sandboxes by push

Citizen quota ratios are set per service (`citizen_quota.railways`, `citizen_quota.wildlife`), along with `quota.release_hours`. They are approved in the portal and stored in the gateway's `policy_values`. When they change, the gateway pushes them to the sandboxes (`PUT /admin/quota`), which re-split citizen seats on future runs and slots. Environment variables no longer set them.

## D14. Deferred for now

Decided on 28 Nov:
- **Out of scope for now:** observability (section 14 and trace links), citizen voice (speech-to-text and Gemini-TTS) and i18n.
- **Polling instead of SSE:** citizen and partner pages poll instead of using SSE. The gateway's `/events` stream needs a partner agent token, which portal users do not have.
- **Consent opens in a new page:** the hotel opens the government consent page instead of embedding it, because the guest signs in on the government origin.
- **No partner public key stored:** `partners.webhook_public_key` is not stored, because partners never sign requests to the government in this design.
- **Agent keys need local auth:** creating agent keys through the WSO2 admin API is not implemented, so key management needs `AUTH_PROVIDER=local`.

## D15. Tokens are bound to the app they were issued for

Every service checks which application a token was issued for (`aud`, `azp` or `client_id`):
- **Gov portal API:** accepts only tokens issued to the government web app (`WSO2_CEYLONGATE_CLIENT_ID`) or, for staff, the dedicated MFA-enforced staff web app (`WSO2_STAFF_CLIENT_ID`). When `WSO2_STAFF_CLIENT_ID` is configured, staff endpoints require tokens issued to that client.
- **Hotel agent:** accepts only tokens issued to the concierge web app (`WSO2_CINNAMON_CLIENT_ID`).
- **Gateway, people:** consent pages and the partner portal need a government web app token.
- **Gateway, agents:** agent and on-behalf-of tokens must belong to a live, registered key of the partner. MCP and A2A calls also need `WSO2_MCP_RESOURCE` in `aud`. This is always checked with local tokens, and with WSO2 tokens once `WSO2_MCP_AUDIENCE_CHECK=true`.

Staff sign-in must show multi-factor authentication in `amr` or `acr` (`STAFF_MFA_METHODS`). Because identity providers may emit `amr`/`acr` only on the OIDC `id_token`, clients may send `X-CG-Id-Token`; services verify its signature, issuer, `sub`, client binding, and OIDC `at_hash` against the bearer `access_token` before trusting its `amr`/`acr`. Staff and partner portal users are matched by email only when `email_verified` is true.

The MCP endpoint answers missing or invalid tokens with HTTP 401 and `WWW-Authenticate: Bearer resource_metadata=...` (RFC 9728), so MCP clients can find the authorization server. In local mode, a person has the same subject in both web apps (their email), as they would with WSO2.
