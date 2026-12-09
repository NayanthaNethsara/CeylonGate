import httpx
from cg_common.config import get_settings

from cg_portal.citizen_ai.guardrails.callbacks import build_adk_callbacks
from cg_portal.citizen_ai.guardrails.model_armor import ModelArmorClient
from cg_portal.citizen_ai.guardrails.policy import (
    GuardrailVerdict,
    check_model_output,
    check_user_input,
    localized_refusal,
)
from cg_portal.citizen_ai.guardrails.shieldgemma import ShieldGemmaClient


def build_safety_client(
    transport: httpx.AsyncBaseTransport | None = None,
) -> ShieldGemmaClient | ModelArmorClient:
    if get_settings().ai_stack == "self_hosted":
        return ShieldGemmaClient(transport=transport)
    return ModelArmorClient(transport=transport)


__all__ = [
    "GuardrailVerdict",
    "ModelArmorClient",
    "ShieldGemmaClient",
    "build_adk_callbacks",
    "build_safety_client",
    "check_model_output",
    "check_user_input",
    "localized_refusal",
]
