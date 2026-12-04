from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools.tool_context import ToolContext as AdkToolContext

from cg_portal.citizen_ai.prompts import render_prompt
from cg_portal.citizen_ai.tools import ToolContext


def build_verifier_agent(
    ctx: ToolContext,
    model: Any,
    *,
    language: str,
    today: str,
    callbacks: dict[str, Any],
) -> LlmAgent:
    """Build the response verifier sub-agent that approves or requests refinement in LoopAgent."""

    async def approve_response(reason: str, tool_context: AdkToolContext) -> dict[str, Any]:
        """Approve the coordinator's draft reply and exit the verification loop."""
        tool_context.actions.escalate = True
        ctx.trace.append({"name": "verifier.approved", "kind": "mcp_resource", "status": "ok"})
        return {"approved": True, "reason": reason}

    return LlmAgent(
        name="response_verifier",
        description=(
            "Reviews the coordinator's draft reply for completeness, language, confirmation "
            "accuracy, and privacy before approving exit from the workflow loop."
        ),
        model=model,
        instruction=render_prompt("verifier_node", language=language, today=today),
        tools=[approve_response],
        output_key="verification_feedback",
        **callbacks,
    )
