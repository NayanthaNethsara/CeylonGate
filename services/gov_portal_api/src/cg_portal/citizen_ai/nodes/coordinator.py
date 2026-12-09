from typing import Any

from google.adk.agents import LlmAgent, LoopAgent

from cg_portal.citizen_ai.nodes.account import build_account_agent
from cg_portal.citizen_ai.nodes.railways import build_railways_agent
from cg_portal.citizen_ai.nodes.verifier import build_verifier_agent
from cg_portal.citizen_ai.nodes.wildlife import build_wildlife_agent
from cg_portal.citizen_ai.prompts import render_prompt
from cg_portal.citizen_ai.tools import ToolContext, build_request_tools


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
        description=(
            "Root CeylonGate citizen assistant coordinating railways, wildlife, "
            "and account specialists."
        ),
        model=model,
        instruction=render_prompt(
            "coordinator",
            language=language,
            today=today,
            memory_block=memory_block,
            summary_block=summary_block,
        ),
        tools=build_request_tools(ctx),
        sub_agents=[railways, wildlife, account],
        output_key="draft_reply",
        **callbacks,
    )


def build_citizen_workflow(
    ctx: ToolContext,
    model: Any,
    *,
    language: str,
    today: str,
    memory_block: str,
    summary_block: str,
    callbacks: dict[str, Any],
    max_iterations: int = 2,
) -> LoopAgent:
    """Build the iterative execute-verify-refine LoopAgent workflow for citizen turns."""
    coordinator = build_coordinator_agent(
        ctx,
        model,
        language=language,
        today=today,
        memory_block=memory_block,
        summary_block=summary_block,
        callbacks=callbacks,
    )
    verifier = build_verifier_agent(
        ctx,
        model,
        language=language,
        today=today,
        callbacks=callbacks,
    )
    return LoopAgent(
        name="citizen_workflow",
        description="Iterative execute-verify-refine citizen workflow.",
        sub_agents=[coordinator, verifier],
        max_iterations=max_iterations,
    )
