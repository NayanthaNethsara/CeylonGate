# Personal Data Protection Act (PDPA) Compliance Notes

This document records how CeylonGate aligns with Sri Lanka's **Personal Data Protection Act No. 9 of 2022 (PDPA)**. It reflects the implemented technical controls and operational procedures in the platform.

## 1. Roles and Scope

- **Government Controllers:** Participating ministries (Department of Railways, Department of Wildlife Conservation, Department of Immigration and Emigration) determine the purpose and means of processing statutory booking, permit, refund, and ETA records.
- **Platform Processor / Operator:** CeylonGate (`gov-portal-api`, `gateway`, `sovereign-agent`) mediates access, enforces citizen consent, maintains immutable audit logs, and tokenizes personal identifiers before external model calls.
- **Licensed Private Partners:** Third-party travel agents interact only through governed MCP/A2A endpoints with time-bound, purpose-specific On-Behalf-Of (OBO) citizen consent.

## 2. Lawful Basis for Processing (PDPA Schedule I)

| Processing Activity | Lawful Basis | Technical Control |
|---|---|---|
| Direct citizen bookings, permits, closures, refunds, and group requests | Necessary for performing a task carried out in the public interest or exercise of official authority | Citizen JWT/NIC authentication; gateway policy pipeline (`cg_gateway/pipeline/`) |
| Partner-initiated lookups, bookings, and ETA submissions | Explicit consent of the data subject (revocable at any time) | `Consent` record with `limits`, `expires_at`, sealed `travellers_enc`, and OBO token check |
| Hash-chained audit trail and activity log | Compliance with statutory accountability and public-record obligations | `gw.audit_entries` (`cg_gateway/audit_log.py`), `GET /auditor/verify`, `GET /citizen/data-log` |
| Public impact metrics (`/impact`) | Aggregate statistical reporting with k-anonymity threshold | Counts under `5` are suppressed in `cg_portal/impact.py` |

## 3. Data Minimization and Privacy-by-Design

- **Pseudonymous user references:** Citizens are indexed by HMAC-SHA256 `user_ref(nic)` (`PII_HASH_KEY`) across sessions, tasks, consents, and notifications rather than storing raw NIC numbers in plain application logs.
- **Pre-model PII vaulting:** Before prompts reach any LLM (`cg_portal/citizen_ai/privacy/vault.py`), raw NICs, phone numbers, and passport numbers are replaced with session tokens (`SELF`, `<PII:NIC_1>`, `<PII:PHONE_1>`) and resolved back only inside deterministic tool dispatch.
- **Sealed confirmation payloads:** Pending citizen actions (`portal.citizen_pending_actions`) and assisted-session citizen NICs (`portal.assisted_sessions`) are authenticated-encrypted at rest (`cg_common/sealing.py`).
- **Scrubbed notifications & SMS:** Outbound email and SMS payloads (`cg_portal/citizen_ai/notifications/queue.py`) strip NIC, passport, phone, and internal ID patterns before storage or dispatch.
- **Transport hygiene:** Staff live event streams use a short-lived (30s), single-use Redis ticket (`POST /events/ticket` -> `GET /events?ticket=...`) so bearer tokens never appear in URLs or proxy logs.

## 4. Retention and Automated Deletion

Retention windows are policy-controlled (`portal.policies`) via the two-person approval workflow and enforced hourly by `portal.retention` (`cg_portal/retention.py`):

- **`retention.chat_days` (default `30` days):** Deletes inactive `CitizenSession`, `CitizenMessage`, and `CitizenPendingAction` rows after inactivity, unless still referenced by an open or recently closed request.
- **`retention.closed_request_days` (default `90` days):** Deletes closed `CitizenTask` rows after closure.
- **`retention.notification_days` (default `90` days):** Deletes citizen notification inbox rows (`CitizenNotification`) and staff inbox rows (`StaffNotification`).

## 5. Data Subject Rights (Part II of PDPA)

- **Right of Access:**
  - `GET /citizen/export` ("Download my data" on `/privacy`) compiles the citizen's profile, bookings, consents, requests, notification inbox, unsealed conversation transcripts (excluding `sealed_vault`), assistant memory, and redacted activity log as a downloadable JSON export.
  - `GET /citizen/data-log` ("Who used your data") lets citizens inspect every non-catalog action taken by themselves, businesses, officers, or automated jobs on their records.
- **Right to Erasure:**
  - `DELETE /citizen/memory` ("Delete chats and memory" on `/privacy`) deletes all assistant chats, saved companions, trip facts, and closed requests while preserving open requests waiting on government officers.
- **Right to Withdraw Consent:**
  - `POST /citizen/consents/{id}/withdraw` and `POST /citizen/consents/withdraw-all` revoke active partner permissions immediately and fail subsequent partner gateway calls with `CONSENT_INVALID`.
- **Assisted Counter Mode Boundaries:**
  - Counter sessions (`/staff/assist/*`) require an SMS one-time code read back by the citizen (or an audited in-person NIC check flagged for review), time out after 30 minutes, issue SMS/email receipts per action, and explicitly block staff from performing consent changes, memory deletion, or data exports (`FORBIDDEN`).

## 6. Cross-Border Data Transfers (Section 26)

CeylonGate defaults to **`AI_STACK=self_hosted`**, keeping all LLM inference (`vllm`), speech-to-text (`gemma-audio` / `whisper`), safety classification (`shieldgemma`), text-to-speech (`espeak-ng`), and identity/MFA (`thunderid`) inside government infrastructure so no citizen data crosses borders.

When `AI_STACK=google` is enabled explicitly (as in `.env.example` and hosted demo environments), prompts are tokenized by `PiiVault` before reaching Gemini, and raw NIC/passport/booking records stay in the government PostgreSQL database. See [self-hosted.md](self-hosted.md) for the full service and residency matrix.

## 7. Data Protection Officer (DPO)

Before onboarding pilot agencies or real citizen traffic, designate a government DPO under Part III of the PDPA and publish their contact details in the citizen portal privacy notice:

- **Designated Role:** Data Protection Officer, CeylonGate Government Gateway Programme
- **Contact Email (template):** `dpo@ceylongate.gov.lk`
- **Escalation Path:** Citizen data access/rectification requests exceeding automated self-service -> Ministry Data Controller & DPO review via audit trace ID (`trace_id`).

## 8. Personal Data Breach Response Procedure

1. **Detection & Verification:** Triggered by hash-chain mismatch (`GET /auditor/verify`), anomalous gateway refusals/access patterns, or upstream provider alert.
2. **Containment:** Platform admin revokes compromised partner keys (`POST /admin/partners/{id}/revoke`), suspends compromised staff accounts, or pauses affected ministry integrations (`POST /internal/services/{id}/disable`).
3. **Assessment:** Reconstruct affected principals and actions using gateway `trace_id` correlation (`/internal/audit/trace/{trace_id}`) and `on_behalf_of` indexes without exposing raw NICs in investigation exports.
4. **Authority Notification (within 72 hours):** Report confirmed personal data breaches to the **Data Protection Authority of Sri Lanka** in accordance with PDPA Section 23 timelines, including nature of breach, categories/counts affected, DPO contact, and mitigation steps.
5. **Citizen Notification & Remediation:** Notify affected citizens through the portal notification channel (`cg.notify` email/SMS), rotate signing/sealing keys, and record post-incident corrective policies through the two-person approval workflow.

## 9. Staff Authentication and MFA

Production enforcement requires `AUTH_PROVIDER=wso2` and verified MFA (`STAFF_MFA_REQUIRED=true`, default in `cg_common/config.py`) alongside unique cryptographic secrets (`production_problems()`). Demo environments may leave `STAFF_MFA_REQUIRED=false` with local demo logins for demonstration only and must not carry real citizen data.
