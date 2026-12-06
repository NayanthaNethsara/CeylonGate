import base64
import binascii
import logging
from typing import Literal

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
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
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


async def transcribe_citizen_audio(
    audio_base64: str,
    mime_type: str,
    language_hint: Literal["si", "ta", "en"] = "en",
) -> VoiceTranscriptResult:
    """Transcribe an ephemeral citizen voice clip using Gemini multimodal audio."""
    normalized_mime = normalize_audio_mime(mime_type)
    audio_bytes = decode_audio_base64(audio_base64)
    settings = get_settings()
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
