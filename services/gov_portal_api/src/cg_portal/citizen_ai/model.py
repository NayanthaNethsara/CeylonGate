from typing import Any

from cg_common.config import ModelRole, get_settings


def get_model(role: ModelRole) -> Any:
    settings = get_settings()
    provider = settings.model_provider(role)
    name = settings.model_name(role)
    if provider == "gemini":
        if settings.google_api_key:
            from cg_common.gemini import retry_options
            from google.adk.models import Gemini

            return Gemini(
                model=name,
                client_kwargs={"api_key": settings.google_api_key},
                retry_options=retry_options(),
            )
        return name
    if provider == "vllm":
        from google.adk.models.lite_llm import LiteLlm

        return LiteLlm(model=f"openai/{name}", api_base=settings.model_url(role))
    raise ValueError(f"Unknown model provider {provider} for {role}")
