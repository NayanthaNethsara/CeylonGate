import json
import logging

import httpx
from pydantic import BaseModel, ValidationError

from cg_common.config import ModelRole, get_settings
from cg_common.telemetry import tracer

logger = logging.getLogger(__name__)


class ModelUnavailableError(Exception):
    pass


async def _call_gemini(role: ModelRole, system: str, prompt: str, schema: type[BaseModel]) -> str:
    settings = get_settings()
    if not settings.google_api_key:
        raise ModelUnavailableError("GOOGLE_API_KEY is not set")
    from google import genai
    from google.genai import types

    from cg_common.gemini import http_options

    client = genai.Client(api_key=settings.google_api_key, http_options=http_options())
    response = await client.aio.models.generate_content(
        model=settings.model_name(role),
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0.1,
        ),
    )
    return response.text or ""


async def _call_vllm(role: ModelRole, system: str, prompt: str, schema: type[BaseModel]) -> str:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{settings.model_url(role).rstrip('/')}/chat/completions",
            json={
                "model": settings.model_name(role),
                "temperature": 0.1,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()},
                },
            },
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


async def generate_structured[T: BaseModel](
    role: ModelRole, system: str, prompt: str, schema: type[T]
) -> T | None:
    settings = get_settings()
    call = _call_vllm if settings.model_provider(role) == "vllm" else _call_gemini
    attempt_prompt = prompt
    with tracer("cg_common.structured").start_as_current_span("model.generate") as span:
        span.set_attribute("gen_ai.request.model", settings.model_name(role))
        span.set_attribute("cg.model_role", role)
        for attempt in range(2):
            try:
                raw = await call(role, system, attempt_prompt, schema)
                return schema.model_validate_json(raw)
            except ValidationError as exc:
                logger.warning("model output failed validation on attempt %s", attempt + 1)
                attempt_prompt = (
                    f"{prompt}\n\nYour previous answer was invalid: "
                    f"{json.dumps(exc.errors()[:3], default=str)}. "
                    "Answer again with valid JSON for the schema."
                )
            except (ModelUnavailableError, httpx.HTTPError) as exc:
                logger.warning("model unavailable: %s", exc)
                return None
            except Exception:
                logger.exception("model call failed")
                return None
        return None
