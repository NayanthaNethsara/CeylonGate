import logging

from pydantic import BaseModel, ValidationError

from cg_hotel.config import get_settings

logger = logging.getLogger(__name__)


async def generate_structured[T: BaseModel](system: str, prompt: str, schema: type[T]) -> T | None:
    """JSON from the hotel's model matching `schema`, or None without a working model."""
    settings = get_settings()
    if not settings.google_api_key:
        return None
    from google import genai
    from google.genai import types

    try:
        client = genai.Client(api_key=settings.google_api_key)
        response = await client.aio.models.generate_content(
            model=settings.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                response_schema=schema,
                temperature=0.1,
            ),
        )
        return schema.model_validate_json(response.text or "")
    except ValidationError:
        logger.warning("hotel model returned output that does not match %s", schema.__name__)
        return None
    except Exception:
        logger.exception("hotel model call failed")
        return None
