from typing import Any

from google.adk.agents import LlmAgent

from cg_portal.citizen_ai.nodes.account import build_account_agent
from cg_portal.citizen_ai.nodes.railways import build_railways_agent
from cg_portal.citizen_ai.nodes.wildlife import build_wildlife_agent
from cg_portal.citizen_ai.prompts import render_prompt
from cg_portal.citizen_ai.tools import ToolContext


def build_coordinator_agent(
    ctx: ToolContext,
    model: Any,
    *,
    language: str,
    today: str,
    memory_block: str,
    summary_block: str,
    callbacks: dict[str, Any],
) -> LlmAgent:
    railways = build_railways_agent(ctx, model, language=language, today=today, callbacks=callbacks)
    wildlife = build_wildlife_agent(ctx, model, language=language, today=today, callbacks=callbacks)
    account = build_account_agent(ctx, model, language=language, today=today, callbacks=callbacks)
    return LlmAgent(
        name="citizen_coordinator",
        description="Root CeylonGate citizen assistant coordinating railways, wildlife, and account specialists.",
        model=model,
        instruction=render_prompt(
            "coordinator",
            language=language,
            today=today,
            memory_block=memory_block,
            summary_block=summary_block,
        ),
        sub_agents=[railways, wildlife, account],
        **callbacks,
    )
