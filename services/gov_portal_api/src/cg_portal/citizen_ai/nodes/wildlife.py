from typing import Any

from google.adk.agents import LlmAgent

from cg_portal.citizen_ai.prompts import render_prompt
from cg_portal.citizen_ai.tools import ToolContext, build_wildlife_tools


def build_wildlife_agent(
    ctx: ToolContext,
    model: Any,
    *,
    language: str,
    today: str,
    callbacks: dict[str, Any],
) -> LlmAgent:
    return LlmAgent(
        name="wildlife_node",
        description=(
            "Handles national parks, closures, safari permits, closure refunds, "
            "and warden A2A group requests."
        ),
        model=model,
        instruction=render_prompt("wildlife_node", language=language, today=today),
        tools=build_wildlife_tools(ctx),
        **callbacks,
    )
