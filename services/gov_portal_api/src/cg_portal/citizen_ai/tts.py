"""Server-side read-aloud fallback using eSpeak NG (self-hosted) or Google Cloud TTS."""

import asyncio
import base64
import logging
from typing import Literal

import httpx
from cg_common.config import get_settings
from cg_common.errors import CGError
from pydantic import BaseModel

from cg_portal.citizen_ai.privacy.patterns import (
    INTERNAL_ID_PATTERN,
    NIC_PATTERN,
    PASSPORT_PATTERN,
    PHONE_PATTERN,
)

logger = logging.getLogger(__name__)

_ESPEAK_VOICES: dict[str, str] = {"si": "si", "ta": "ta", "en": "en"}
_GOOGLE_VOICES: dict[str, tuple[str, str]] = {
    "si": ("si-LK", "si-LK-Standard-A"),
    "ta": ("ta-IN", "ta-IN-Standard-A"),
    "en": ("en-GB", "en-GB-Standard-A"),
}


class TTSResult(BaseModel):
    audio_base64: str
    mime_type: str
    provider: str


def _scrub_for_speech(text: str) -> str:
    cleaned = NIC_PATTERN.sub("redacted", text)
    cleaned = PHONE_PATTERN.sub("redacted", cleaned)
    cleaned = PASSPORT_PATTERN.sub("redacted", cleaned)
    return INTERNAL_ID_PATTERN.sub("reference", cleaned).strip()


async def _speak_espeak(text: str, language: Literal["si", "ta", "en"]) -> TTSResult:
    voice = _ESPEAK_VOICES.get(language, "en")
    try:
        proc = await asyncio.create_subprocess_exec(
            "espeak-ng",
            "-v",
            voice,
            "--stdout",
            "--",
            text,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError as exc:
        raise CGError(
            "SERVICE_UNAVAILABLE", "Read-aloud voice (eSpeak NG) is not installed."
        ) from exc
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0 or not stdout:
        logger.warning("espeak-ng exited %s: %s", proc.returncode, stderr.decode(errors="ignore"))
        raise CGError("UPSTREAM_ERROR", "Could not generate read-aloud audio.")
    return TTSResult(
        audio_base64=base64.b64encode(stdout).decode("ascii"),
        mime_type="audio/wav",
        provider="espeak",
    )


async def _speak_google_tts(
    text: str,
    language: Literal["si", "ta", "en"],
    api_key: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> TTSResult:
    lang_code, voice_name = _GOOGLE_VOICES.get(language, _GOOGLE_VOICES["en"])
    url = "https://texttospeech.googleapis.com/v1/text:synthesize"
    payload = {
        "input": {"text": text},
        "voice": {"languageCode": lang_code, "name": voice_name},
        "audioConfig": {"audioEncoding": "MP3"},
    }
    try:
        async with httpx.AsyncClient(timeout=15.0, transport=transport) as client:
            response = await client.post(url, json=payload, headers={"X-Goog-Api-Key": api_key})
            response.raise_for_status()
            audio_b64 = str(response.json().get("audioContent") or "")
    except httpx.HTTPError as exc:
        logger.warning("Google Cloud TTS failed: %s", type(exc).__name__)
        raise CGError("UPSTREAM_ERROR", "Could not generate read-aloud audio right now.") from exc
    if not audio_b64:
        raise CGError("UPSTREAM_ERROR", "Google Cloud TTS returned empty audio.")
    return TTSResult(audio_base64=audio_b64, mime_type="audio/mpeg", provider="google")


async def synthesize_speech(text: str, language: Literal["si", "ta", "en"] = "en") -> TTSResult:
    """Synthesize speech for a citizen reply using the configured self-hosted or Google TTS."""
    safe_text = _scrub_for_speech(text)
    if not safe_text:
        raise CGError("VALIDATION_ERROR", "Nothing to read aloud.")
    settings = get_settings()
    provider = settings.resolved_tts_provider()
    if provider == "google":
        api_key = settings.google_tts_api_key or settings.google_api_key
        if not api_key:
            raise CGError("SERVICE_UNAVAILABLE", "Google Cloud TTS is not configured.")
        return await _speak_google_tts(safe_text, language, api_key)
    return await _speak_espeak(safe_text, language)
