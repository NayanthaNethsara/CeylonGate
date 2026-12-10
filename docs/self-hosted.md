# Self-Hosted Deployment Guide

CeylonGate defaults to `AI_STACK=self_hosted` so Sri Lankan citizen and government records never leave government-controlled infrastructure. Managed Google services (`AI_STACK=google`) are selected explicitly in `.env.example` and the hosted demo environment.

## Hardware & GPU Sizing

| Service | Model / Software | Role | Minimum VRAM / RAM | Notes |
|---|---|---|---|---|
| `vllm` | `google/gemma-4-31b-it` | Citizen, Officer & Sovereign reasoning | 64–80 GB VRAM (e.g. A100 80 GB or 2x L40S) | FP8/BF16 quantized or tensor-parallel |
| `gemma-audio` | `google/gemma-4-e4b-it` | Sinhala / Tamil / English STT | 12–16 GB VRAM (e.g. L4 24 GB) | OpenAI-compatible audio chat endpoint on `:8001` |
| `whisper` | `faster-whisper-medium` | Fallback STT when Gemma audio fails | 4–8 GB RAM (CPU) or 4 GB VRAM | Configured via `WHISPER_URL=http://whisper:8002/v1` |
| `shieldgemma` | `google/shieldgemma-9b` | Input & output safety classification | 24 GB VRAM (e.g. L4 / A10G) | Runs alongside deterministic regex guardrails |
| `gov-portal-api` | `espeak-ng` | Server-side read-aloud fallback | < 100 MB RAM (CPU) | Used when the citizen's browser lacks a Sinhala/Tamil voice |
| `thunderid` | ThunderID (Go, Apache 2.0; started by WSO2, now an LF Decentralized Trust project) | Self-hosted OAuth 2.1 / OIDC, MFA, agent identities | < 1 GB RAM | Self-hosted counterpart of Asgardeo; console on `:8090` |

## Cross-Border Data Residency Comparison

| Data Category | `AI_STACK=self_hosted` (Default) | `AI_STACK=google` (Demo / Cloud) |
|---|---|---|
| Citizen NICs, passports, phone numbers | Never leaves government DB; tokenized in `PiiVault` before reaching any model | Tokenized in `PiiVault` before reaching Gemini; raw PII stays in Sri Lanka DB |
| Citizen chat prompts (tokenized) | Processed on local `vllm` inside `gov-net` (zero cross-border egress) | Sent to Google Gemini API (tokenized, no raw NIC/phone) |
| Safety screening | Deterministic rules + local `shieldgemma` inside `gov-net` | Deterministic rules + optional Google Cloud Model Armor |
| Voice input audio | Ephemeral memory -> local `gemma-audio` / `whisper` (not stored) | Ephemeral memory -> Gemini audio API (not stored) |
| Read-aloud output | Browser `speechSynthesis` -> local `espeak-ng` WAV | Browser `speechSynthesis` -> optional Google Cloud TTS MP3 |
| Identity & MFA tokens | Local `thunderid` container (`8090`) | WSO2 Asgardeo (hosted) |

## Starting the Self-Hosted Stack

1. Leave `AI_STACK` unset (defaults to `self_hosted`) or set:
   ```sh
   AI_STACK=self_hosted
   WHISPER_URL=http://whisper:8002/v1
   ```
2. Launch all government services plus the self-hosted models and ThunderID:
   ```sh
   docker compose --profile selfhost up -d --build
   ```
3. To verify that `espeak-ng` is available in `gov-portal-api`, ensure `espeak-ng` is installed in the portal container image when building for air-gapped or self-hosted deployments.

## Identity: ThunderID

Asgardeo is a hosted service, so citizen and staff sign-ins leave the country. The self-hosted choice is [ThunderID](https://thunderid.dev/), an open-source identity server in Go started by WSO2. It runs as the `thunderid` service in the `selfhost` profile (`ghcr.io/thunder-id/thunderid`, console at `https://localhost:8090/console`).

The services only rely on standard OIDC: they check tokens against `WSO2_JWKS_URL` and `WSO2_ISSUER`, so pointing those at ThunderID needs no code change. Three things are Asgardeo-specific today and must be confirmed on ThunderID before a pilot:

- The sign-in pages use Asgardeo's app-native sign-in API (`/oauth2/authorize` with `response_mode=direct`, then `/oauth2/authn`). ThunderID has headless, API-driven flows; the web apps' flow client needs an adapter for them.
- Partner agents are recognised by the `aut` claim (`AGENT` / `APPLICATION`) or `cg_partner_id`. ThunderID has first-class agent identities; map their claim in `cg_common.auth.principal_from_claims`.
- Staff MFA: `STAFF_MFA_METHODS` must list the `amr` values ThunderID writes for its OTP and passkey steps.

Cinnamon Life is a demo partner and uses no identity provider: testers sign in with one username and password from `.env.hotel` (`services/hotel_agent/README.md`).

