from typing import Any

from google.adk.agents import LlmAgent

from cg_portal.citizen_ai.prompts import render_prompt
from cg_portal.citizen_ai.tools import ToolContext, build_account_tools


def build_account_agent(
    ctx: ToolContext,
    model: Any,
    *,
    language: str,
    today: str,
    callbacks: dict[str, Any],
) -> LlmAgent:
    return LlmAgent(
        name="account_node",
        description=(
            "Handles citizen profile, family companions, unread alerts, bookings list, "
            "data consents, and data log."
        ),
        model=model,
        instruction=render_prompt("account_node", language=language, today=today),
        tools=build_account_tools(ctx),
        **callbacks,
    )
