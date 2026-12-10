import base64
import binascii
import json
import logging
from typing import Any, Literal

import httpx
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.telemetry import tracer
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)

MAX_AUDIO_BYTES = 6 * 1024 * 1024
ALLOWED_AUDIO_MIME_TYPES = frozenset(
    {
        "audio/webm",
        "audio/ogg",
        "audio/mp4",
        "audio/mpeg",
        "audio/wav",
        "audio/x-m4a",
        "audio/aac",
    }
)

_VOICE_SYSTEM_PROMPT = (
    "You transcribe citizen voice requests for CeylonGate, a Sri Lankan government services "
    "portal supporting Sinhala, Tamil, English, Singlish, and Tanglish. "
    "Transcribe only what is clearly spoken without translating away from the speaker's "
    "spoken language. Common Sri Lankan entities include Kandy, Colombo Fort, Peradeniya, "
    "Hatton, Nanu Oya, Haputale, Ella, Podi Menike, Udarata Menike, Ella Odyssey, Denuwara "
    "Menike, Yala National Park, Udawalawe, Wilpattu, Horton Plains, and NIC numbers. "
    "If there is only silence or unintelligible noise, return an empty transcript."
)


class VoiceTranscriptResult(BaseModel):
    transcript: str = Field(default="")
    detected_language: Literal["si", "ta", "en"] = "en"


def normalize_audio_mime(mime_type: str) -> str:
    """Strip codec parameters, normalize aliases, and validate supported audio MIME types."""
    base = mime_type.split(";")[0].strip().lower()
    if base not in ALLOWED_AUDIO_MIME_TYPES:
        raise CGError("VALIDATION_ERROR", "Unsupported audio format.")
    return "audio/mp4" if base == "audio/x-m4a" else base


def decode_audio_base64(audio_base64: str) -> bytes:
    """Decode base64 audio bytes in memory and enforce non-empty and maximum size bounds."""
    payload = audio_base64.strip()
    if payload.startswith("data:") and ";base64," in payload:
        payload = payload.split(";base64,", 1)[1].strip()
    if not payload:
        raise CGError("VALIDATION_ERROR", "Audio payload is empty.")
    try:
        audio_bytes = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise CGError("VALIDATION_ERROR", "Invalid audio data.") from exc
    if not audio_bytes:
        raise CGError("VALIDATION_ERROR", "Audio payload is empty.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise CGError("VALIDATION_ERROR", "Audio recording is too large.")
    return audio_bytes


async def _generate_transcript(
    audio_bytes: bytes,
    normalized_mime: str,
    language_hint: Literal["si", "ta", "en"],
    model_name: str,
    api_key: str,
) -> VoiceTranscriptResult:
    from cg_common.gemini import http_options
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key, http_options=http_options())
    prompt = (
        f"UI language hint: {language_hint}. "
        "Return strict JSON matching the schema with the faithful transcript and detected_language."
    )
    response = await client.aio.models.generate_content(
        model=model_name,
        contents=[types.Part.from_bytes(data=audio_bytes, mime_type=normalized_mime), prompt],
        config=types.GenerateContentConfig(
            system_instruction=_VOICE_SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=VoiceTranscriptResult,
            temperature=0.0,
        ),
    )
    raw = (response.text or "").strip()
    if not raw:
        return VoiceTranscriptResult(transcript="", detected_language=language_hint)
    try:
        parsed = VoiceTranscriptResult.model_validate_json(raw)
        return VoiceTranscriptResult(
            transcript=parsed.transcript.strip(),
            detected_language=parsed.detected_language,
        )
    except ValidationError:
        return VoiceTranscriptResult(transcript=raw, detected_language=language_hint)


_AUDIO_FORMAT_BY_MIME: dict[str, tuple[str, str]] = {
    "audio/webm": ("webm", "audio.webm"),
    "audio/ogg": ("ogg", "audio.ogg"),
    "audio/mp4": ("mp4", "audio.mp4"),
    "audio/mpeg": ("mp3", "audio.mp3"),
    "audio/wav": ("wav", "audio.wav"),
    "audio/aac": ("aac", "audio.aac"),
}


def _parse_transcript_payload(
    raw: str, language_hint: Literal["si", "ta", "en"]
) -> VoiceTranscriptResult:
    cleaned = raw.strip()
    if not cleaned:
        return VoiceTranscriptResult(transcript="", detected_language=language_hint)
    try:
        parsed = VoiceTranscriptResult.model_validate_json(cleaned)
        return VoiceTranscriptResult(
            transcript=parsed.transcript.strip(),
            detected_language=parsed.detected_language,
        )
    except ValidationError:
        return VoiceTranscriptResult(transcript=cleaned, detected_language=language_hint)


async def _transcribe_gemma_audio(
    audio_bytes: bytes,
    normalized_mime: str,
    language_hint: Literal["si", "ta", "en"],
    model_name: str,
    base_url: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> VoiceTranscriptResult:
    audio_format, _filename = _AUDIO_FORMAT_BY_MIME.get(normalized_mime, ("wav", "audio.wav"))
    encoded = base64.b64encode(audio_bytes).decode("ascii")
    prompt = (
        f"UI language hint: {language_hint}. "
        "Return strict JSON matching {transcript, detected_language} "
        "with detected_language in si|ta|en."
    )
    payload: dict[str, Any] = {
        "model": model_name,
        "temperature": 0.0,
        "messages": [
            {"role": "system", "content": _VOICE_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "input_audio",
                        "input_audio": {"data": encoded, "format": audio_format},
                    },
                ],
            },
        ],
    }
    async with httpx.AsyncClient(timeout=30.0, transport=transport) as client:
        response = await client.post(f"{base_url.rstrip('/')}/chat/completions", json=payload)
        response.raise_for_status()
        content = ((response.json().get("choices") or [{}])[0].get("message") or {}).get(
            "content"
        ) or ""
    return _parse_transcript_payload(content, language_hint)


async def _transcribe_whisper(
    audio_bytes: bytes,
    normalized_mime: str,
    language_hint: Literal["si", "ta", "en"],
    base_url: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> VoiceTranscriptResult:
    _fmt, filename = _AUDIO_FORMAT_BY_MIME.get(normalized_mime, ("wav", "audio.wav"))
    async with httpx.AsyncClient(timeout=30.0, transport=transport) as client:
        response = await client.post(
            f"{base_url.rstrip('/')}/audio/transcriptions",
            data={"model": "whisper-1", "language": language_hint},
            files={"file": (filename, audio_bytes, normalized_mime)},
        )
        response.raise_for_status()
        body = response.json()
    text = str(body.get("text") or "").strip()
    detected = str(body.get("language") or language_hint).lower()
    lang: Literal["si", "ta", "en"] = detected if detected in ("si", "ta", "en") else language_hint  # type: ignore[assignment]
    return VoiceTranscriptResult(transcript=text, detected_language=lang)


async def _transcribe_self_hosted(
    audio_bytes: bytes,
    normalized_mime: str,
    language_hint: Literal["si", "ta", "en"],
    *,
    stt_url: str,
    stt_model: str,
    whisper_url: str,
) -> VoiceTranscriptResult:
    if not stt_url and not whisper_url:
        raise CGError("SERVICE_UNAVAILABLE", "Voice transcription is not configured right now.")
    last_error: Exception | None = None
    if stt_url:
        try:
            result = await _transcribe_gemma_audio(
                audio_bytes, normalized_mime, language_hint, stt_model, stt_url
            )
            if result.transcript or not whisper_url:
                return result
        except (httpx.HTTPError, json.JSONDecodeError, ValueError) as exc:
            logger.warning("Gemma audio transcription failed: %s", type(exc).__name__)
            last_error = exc
    if whisper_url:
        try:
            return await _transcribe_whisper(
                audio_bytes, normalized_mime, language_hint, whisper_url
            )
        except (httpx.HTTPError, json.JSONDecodeError, ValueError) as exc:
            logger.warning("Whisper fallback transcription failed: %s", type(exc).__name__)
            last_error = exc
    raise CGError("UPSTREAM_ERROR", "Could not transcribe voice audio right now.") from last_error


async def transcribe_citizen_audio(
    audio_base64: str,
    mime_type: str,
    language_hint: Literal["si", "ta", "en"] = "en",
) -> VoiceTranscriptResult:
    """Transcribe an ephemeral citizen voice clip via Gemma/Whisper (self-hosted) or Gemini."""
    normalized_mime = normalize_audio_mime(mime_type)
    audio_bytes = decode_audio_base64(audio_base64)
    settings = get_settings()

    if settings.ai_stack == "self_hosted":
        with tracer("cg_portal.citizen_ai.voice").start_as_current_span(
            "citizen.voice.transcribe"
        ) as span:
            span.set_attribute("gen_ai.request.model", settings.stt_model)
            span.set_attribute("cg.audio_bytes", len(audio_bytes))
            return await _transcribe_self_hosted(
                audio_bytes,
                normalized_mime,
                language_hint,
                stt_url=settings.stt_model_url.strip(),
                stt_model=settings.stt_model,
                whisper_url=settings.whisper_url.strip(),
            )

    if not settings.google_api_key:
        raise CGError("SERVICE_UNAVAILABLE", "Voice transcription is not configured right now.")

    with tracer("cg_portal.citizen_ai.voice").start_as_current_span(
        "citizen.voice.transcribe"
    ) as span:
        span.set_attribute("gen_ai.request.model", settings.citizen_voice_model)
        span.set_attribute("cg.audio_bytes", len(audio_bytes))
        try:
            return await _generate_transcript(
                audio_bytes,
                normalized_mime,
                language_hint,
                settings.citizen_voice_model,
                settings.google_api_key,
            )
        except CGError:
            raise
        except Exception as exc:
            logger.warning("Gemini voice transcription failed: %s", type(exc).__name__)
            raise CGError("UPSTREAM_ERROR", "Could not transcribe voice audio right now.") from exc
