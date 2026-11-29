import logging
from typing import Any

import httpx
from cg_common.config import get_settings

from cg_portal.citizen_ai.guardrails.policy import GuardrailVerdict

logger = logging.getLogger(__name__)


class ModelArmorClient:
    """Async REST client for Google Cloud Model Armor prompt and response sanitization."""

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    def _endpoint(self, action: str) -> str | None:
        settings = get_settings()
        if (
            not settings.model_armor_enabled
            or not settings.model_armor_project
            or not settings.model_armor_template_id
        ):
            return None
        location = settings.model_armor_location or "us-central1"
        return (
            f"https://modelarmor.{location}.rep.googleapis.com/v1/"
            f"projects/{settings.model_armor_project}/locations/{location}/"
            f"templates/{settings.model_armor_template_id}:{action}"
        )

    def _bearer_token(self) -> str | None:
        try:
            import google.auth
            from google.auth.transport.requests import Request

            credentials, _ = google.auth.default(
                scopes=["https://www.googleapis.com/auth/cloud-platform"]
            )
            credentials.refresh(Request())
            return str(credentials.token) if credentials.token else None
        except Exception:
            return None

    async def _sanitize(self, action: str, payload: dict[str, Any]) -> GuardrailVerdict:
        url = self._endpoint(action)
        if url is None:
            return GuardrailVerdict(allowed=True)
        headers: dict[str, str] = {"Content-Type": "application/json"}
        token = self._bearer_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            async with httpx.AsyncClient(timeout=5.0, transport=self._transport) as client:
                response = await client.post(url, json=payload, headers=headers)
            if not response.is_success:
                logger.warning("Model Armor %s HTTP %s", action, response.status_code)
                return GuardrailVerdict(allowed=True)
            data = response.json()
            state = (data.get("sanitizationResult") or {}).get("filterMatchState")
            if state == "MATCH_FOUND":
                return GuardrailVerdict(
                    allowed=False,
                    category="model_armor",
                    reason=f"Model Armor {action} matched safety filter",
                )
        except Exception as exc:
            logger.warning("Model Armor %s failed, falling back to local policy: %s", action, exc)
        return GuardrailVerdict(allowed=True)

    async def check_prompt(self, text: str) -> GuardrailVerdict:
        return await self._sanitize("sanitizeUserPrompt", {"userPromptData": {"text": text}})

    async def check_response(self, text: str) -> GuardrailVerdict:
        return await self._sanitize("sanitizeModelResponse", {"modelResponseData": {"text": text}})
