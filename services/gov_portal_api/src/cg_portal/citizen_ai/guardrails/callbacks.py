from typing import Any

from cg_common.config import get_settings
from google.adk.models import LlmRequest, LlmResponse
from google.genai import types

from cg_portal.citizen_ai.guardrails.model_armor import ModelArmorClient
from cg_portal.citizen_ai.guardrails.policy import (
    check_model_output,
    check_user_input,
    localized_refusal,
)
from cg_portal.citizen_ai.guardrails.shieldgemma import ShieldGemmaClient
from cg_portal.citizen_ai.tools.context import ToolContext


def _latest_user_text(llm_request: LlmRequest) -> str:
    for content in reversed(llm_request.contents or []):
        if getattr(content, "role", None) == "user" and getattr(content, "parts", None):
            texts = [part.text for part in content.parts if getattr(part, "text", None)]
            if texts:
                return "\n".join(texts)
    return ""


def build_adk_callbacks(
    ctx: ToolContext, armor_client: ModelArmorClient | ShieldGemmaClient | None = None
) -> dict[str, Any]:
    """Create ADK before_model, before_tool, and after_model guardrail callbacks."""
    if armor_client is not None:
        armor: ModelArmorClient | ShieldGemmaClient = armor_client
    elif get_settings().ai_stack == "self_hosted":
        armor = ShieldGemmaClient()
    else:
        armor = ModelArmorClient()

    async def before_model_callback(
        _callback_context: Any, llm_request: LlmRequest
    ) -> LlmResponse | None:
        text = _latest_user_text(llm_request)
        if not text:
            return None
        verdict = check_user_input(text)
        if verdict.allowed:
            verdict = await armor.check_prompt(text)
        if not verdict.allowed:
            ctx.trace.append({"name": "guardrail.input", "kind": "mcp_resource", "status": "error"})
            refusal = localized_refusal(ctx.language, verdict.category or "prompt_injection")
            return LlmResponse(
                content=types.Content(role="model", parts=[types.Part(text=refusal)])
            )
        return None

    async def before_tool_callback(
        tool: Any, _args: dict[str, Any], _tool_context: Any
    ) -> dict[str, Any] | None:
        max_calls = get_settings().citizen_max_tool_calls_per_turn
        if ctx.tool_calls_count >= max_calls:
            ctx.trace.append(
                {
                    "name": f"guardrail.tool_limit.{getattr(tool, 'name', 'tool')}",
                    "kind": "mcp_resource",
                    "status": "error",
                }
            )
            return {
                "error": "TOOL_LIMIT",
                "message": (
                    "Too many tool steps in one turn. "
                    "Please answer using the information gathered so far."
                ),
            }
        ctx.tool_calls_count += 1
        return None

    async def after_model_callback(
        _callback_context: Any, llm_response: LlmResponse
    ) -> LlmResponse | None:
        content = llm_response.content
        if not content or not content.parts:
            return None
        changed = False
        new_parts: list[types.Part] = []
        combined_text: list[str] = []
        for part in content.parts:
            text = getattr(part, "text", None)
            if text and not getattr(part, "thought", False):
                cleaned, modified = check_model_output(text, ctx.vault)
                if modified:
                    changed = True
                combined_text.append(cleaned)
                new_parts.append(types.Part(text=cleaned))
            else:
                new_parts.append(part)
        if combined_text:
            verdict = await armor.check_response("\n".join(combined_text))
            if not verdict.allowed:
                ctx.trace.append(
                    {"name": "guardrail.output", "kind": "mcp_resource", "status": "error"}
                )
                refusal = localized_refusal(ctx.language, "model_armor")
                return LlmResponse(
                    content=types.Content(role="model", parts=[types.Part(text=refusal)])
                )
        if changed:
            return LlmResponse(content=types.Content(role=content.role or "model", parts=new_parts))
        return None

    return {
        "before_model_callback": before_model_callback,
        "before_tool_callback": before_tool_callback,
        "after_model_callback": after_model_callback,
    }
