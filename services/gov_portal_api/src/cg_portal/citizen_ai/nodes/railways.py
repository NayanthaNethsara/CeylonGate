from typing import Any

from google.adk.agents import LlmAgent

from cg_portal.citizen_ai.prompts import render_prompt
from cg_portal.citizen_ai.tools import ToolContext, build_railways_tools


def build_railways_agent(
    ctx: ToolContext,
    model: Any,
    *,
    language: str,
    today: str,
    callbacks: dict[str, Any],
) -> LlmAgent:
    return LlmAgent(
        name="railways_node",
        description=(
            "Handles Sri Lanka Railways train search, schedules, fares, bookings, "
            "rebooking, and cancellations."
        ),
        model=model,
        instruction=render_prompt("railways_node", language=language, today=today),
        tools=build_railways_tools(ctx),
        **callbacks,
    )
