from typing import Any, Literal

from ceylongate_core.config import Settings, get_settings


class LLMConfigError(Exception):
    pass


def resolve_adk_model(zone: Literal["gov", "b2b"], settings: Settings | None = None) -> str | Any:
    active_settings = settings or get_settings()
    if zone == "gov":
        provider = active_settings.gov_llm_provider
        model = active_settings.gov_llm_model
        api_base = active_settings.gov_llm_api_base
        api_key = active_settings.gov_llm_api_key
    elif zone == "b2b":
        provider = active_settings.b2b_llm_provider
        model = active_settings.b2b_llm_model
        api_base = active_settings.b2b_llm_api_base
        api_key = active_settings.b2b_llm_api_key
    else:
        raise LLMConfigError(f"Unsupported LLM zone: {zone}")

    normalized_provider = provider.strip().lower()
    normalized_model = model.strip()
    if not normalized_model:
        raise LLMConfigError(f"LLM model name is required for zone '{zone}'")

    if normalized_provider == "gemini":
        effective_api_key = api_key.strip() or active_settings.google_api_key.strip()
        if effective_api_key:
            from google.adk.models import Gemini

            return Gemini(model=normalized_model, client_kwargs={"api_key": effective_api_key})
        return normalized_model

    if normalized_provider == "openai_compatible":
        from google.adk.models.lite_llm import LiteLlm

        kwargs: dict[str, Any] = {"model": normalized_model}
        if api_base.strip():
            kwargs["api_base"] = api_base.strip()
        if api_key.strip():
            kwargs["api_key"] = api_key.strip()
        return LiteLlm(**kwargs)

    raise LLMConfigError(f"Unsupported LLM provider '{provider}' for zone '{zone}'")
