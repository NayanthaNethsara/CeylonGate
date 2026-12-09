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
| `wso2-is` | WSO2 Identity Server 7.0 | Self-hosted OIDC / OAuth2 + MFA | 2–4 GB RAM | Optional replacement for Asgardeo Cloud |

## Cross-Border Data Residency Comparison

| Data Category | `AI_STACK=self_hosted` (Default) | `AI_STACK=google` (Demo / Cloud) |
|---|---|---|
| Citizen NICs, passports, phone numbers | Never leaves government DB; tokenized in `PiiVault` before reaching any model | Tokenized in `PiiVault` before reaching Gemini; raw PII stays in Sri Lanka DB |
| Citizen chat prompts (tokenized) | Processed on local `vllm` inside `gov-net` (zero cross-border egress) | Sent to Google Gemini API (tokenized, no raw NIC/phone) |
| Safety screening | Deterministic rules + local `shieldgemma` inside `gov-net` | Deterministic rules + optional Google Cloud Model Armor |
| Voice input audio | Ephemeral memory -> local `gemma-audio` / `whisper` (not stored) | Ephemeral memory -> Gemini audio API (not stored) |
| Read-aloud output | Browser `speechSynthesis` -> local `espeak-ng` WAV | Browser `speechSynthesis` -> optional Google Cloud TTS MP3 |
| Identity & MFA tokens | Local `wso2-is` container (`9443`) | WSO2 Asgardeo Cloud |

## Starting the Self-Hosted Stack

1. Leave `AI_STACK` unset (defaults to `self_hosted`) or set:
   ```sh
   AI_STACK=self_hosted
   WHISPER_URL=http://whisper:8002/v1
   ```
2. Launch all government services plus the self-hosted models and WSO2 Identity Server:
   ```sh
   docker compose --profile selfhost up -d --build
   ```
3. To verify that `espeak-ng` is available in `gov-portal-api`, ensure `espeak-ng` is installed in the portal container image when building for air-gapped or self-hosted deployments.
