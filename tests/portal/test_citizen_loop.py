from types import SimpleNamespace
from typing import Any

from cg_common.config import get_settings
from cg_portal import citizen_agent
from cg_portal.citizen_ai.nodes import build_citizen_workflow, build_verifier_agent
from cg_portal.citizen_ai.privacy import PiiVault
from cg_portal.citizen_ai.tools import ToolContext
from google.adk.agents import LoopAgent
from google.genai import types

from tests.system import Gateway


async def test_citizen_workflow_uses_loop_agent_and_verifier_escalates() -> None:
    vault = PiiVault(self_nic="903450342V")
    ctx = ToolContext(nic="903450342V", session_id="cses_loop", language="en", vault=vault)

    workflow = build_citizen_workflow(
        ctx,
        "gemini-2.5-flash",
        language="en",
        today="2026-11-26 (Thursday)",
        memory_block="",
        summary_block="",
        callbacks={},
        max_iterations=3,
    )
    assert isinstance(workflow, LoopAgent)
    assert workflow.name == "citizen_workflow"
    assert workflow.max_iterations == 3
    assert [agent.name for agent in workflow.sub_agents] == [
        "citizen_coordinator",
        "response_verifier",
    ]

    verifier = build_verifier_agent(
        ctx,
        "gemini-2.5-flash",
        language="en",
        today="2026-11-26 (Thursday)",
        callbacks={},
    )
    approve_fn = verifier.tools[0]
    fake_adk_ctx = SimpleNamespace(actions=SimpleNamespace(escalate=False))
    result = await approve_fn("All criteria satisfied", fake_adk_ctx)
    assert result == {"approved": True, "reason": "All criteria satisfied"}
    assert fake_adk_ctx.actions.escalate is True
    assert ctx.trace[-1] == {"name": "verifier.approved", "kind": "mcp_resource", "status": "ok"}


async def test_citizen_turn_loop_refines_and_hides_verifier_feedback(
    monkeypatch: Any, gateway: Gateway
) -> None:
    from cg_portal.citizen_ai import runtime as runtime_mod

    settings = get_settings()
    monkeypatch.setattr(settings, "citizen_model_provider", "gemini")
    monkeypatch.setattr(settings, "google_api_key", "dummy-key")
    monkeypatch.setattr(settings, "citizen_max_loop_iterations", 2)

    captured_agents: list[Any] = []

    def _event(author: str, text: str) -> Any:
        return SimpleNamespace(
            author=author,
            content=types.Content(role="model", parts=[types.Part(text=text)]),
            is_final_response=lambda: True,
        )

    class LoopingRunner:
        def __init__(self, *, agent: Any, **_kwargs: Any) -> None:
            captured_agents.append(agent)

        async def run_async(self, **_kwargs: Any) -> Any:
            yield _event("citizen_coordinator", "First draft missing safari details.")
            yield _event(
                "response_verifier",
                "INTERNAL CRITIQUE: Add the open Yala Block 5 safari options too.",
            )
            yield _event(
                "citizen_coordinator",
                "Train 1005 departs at 08:45, and Yala Block 5 morning safari slots are open.",
            )
            yield _event("response_verifier", "Approved.")

    monkeypatch.setattr(runtime_mod, "Runner", LoopingRunner)
    reply, session_id, trace, _pending = await citizen_agent.citizen_turn(
        "903450342V",
        "Check Kandy to Ella train and Yala safari slots",
        "en",
        None,
    )
    assert session_id.startswith("cses_")
    assert isinstance(captured_agents[0], LoopAgent)
    assert captured_agents[0].max_iterations == 2
    assert "Train 1005 departs at 08:45" in reply
    assert "INTERNAL CRITIQUE" not in reply
    assert "Approved." not in reply
    assert any(item["name"] == "verifier.refine" for item in trace)
