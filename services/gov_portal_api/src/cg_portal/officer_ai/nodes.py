"""The officer assistant as an ADK Workflow graph.

    START
      -> screen_input         guardrail: injection patterns, then the safety service
           blocked -> refuse
           ok      -> officer_router  (LLM, short prompt: draft, lookup, chat or other)
                        -> route_message
                             draft  -> drafting_node  lookups + draft tools, never publishes
                             lookup -> lookup_node    lookups only
                             chat   -> chat_node      no tools
                             other  -> out_of_scope   fixed reply, no model
      specialist -> hand_to_verifier
           verify -> officer_verifier (LLM) -> review
                       fix  -> back to the same specialist with the verifier's notes
                       done -> screen_output
           skip   -> screen_output   (a plain reply with no draft change and no figures)
      screen_output: leaked instructions, an over-long chat reply, then the safety service

Routing, the verify loop and the guardrails are graph edges and plain code, not model
choices: no message can talk its way past them. Instructions are built when each model call
starts, so every node sees the draft as the tools have left it.
"""

from typing import Any

from cg_common.config import get_settings
from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.workflow import Workflow

from cg_portal.officer_ai.context import OfficerContext
from cg_portal.officer_ai.guardrails import (
    check_officer_input,
    clean_reply,
    needs_verifier,
    refusal,
    screen_reply,
)
from cg_portal.officer_ai.prompts import LANGUAGE_NAMES, fill, load, render
from cg_portal.officer_ai.tools import build_draft_tools, build_lookup_tools
from cg_portal.services.field_changes import target_name

ROUTES = ("draft", "lookup", "chat", "other")


def _draft_lines(ctx: OfficerContext) -> str:
    if not ctx.draft:
        return "(empty)"
    return "\n".join(
        f"- {target_name(change.target)}: {change.interpretation} [{change.action}"
        + (f", {change.from_date} to {change.to_date}" if change.from_date else "")
        + (f", reason: {change.reason}" if change.reason else "")
        + "]"
        for change in ctx.draft.values()
    )


def _history_lines(ctx: OfficerContext) -> str:
    if not ctx.history:
        return "(this is the first message)"
    return "\n\n".join(
        f"Officer: {officer}\nAssistant: {assistant}" for officer, assistant in ctx.history
    )


def _values(ctx: OfficerContext) -> dict[str, str]:
    return {
        "language_name": LANGUAGE_NAMES.get(ctx.language, "English"),
        "today": f"{ctx.today.isoformat()} ({ctx.today:%A})",
        "department": ctx.department,
        "field_state": ctx.field_state,
        "history": _history_lines(ctx),
        "draft": _draft_lines(ctx),
        "actions": load(f"actions_{ctx.department}"),
        "message": ctx.text,
        "reply": ctx.reply,
        "draft_touched": "yes" if ctx.draft_touched else "no",
        "draft_open": "yes" if ctx.draft else "no",
        "recent": (
            f"Officer: {ctx.history[-1][0][:300]} / Assistant: {ctx.history[-1][1][:300]}"
            if ctx.history
            else "(none)"
        ),
        "steps": ", ".join(
            f"{step['tool']} {step['detail']}".strip()
            + ("" if step["status"] == "ok" else " (failed)")
            for step in ctx.steps
            if not step["tool"].startswith(("guardrail.", "verifier.", "router."))
        )
        or "none",
    }


def _instruction(ctx: OfficerContext, node: str) -> Any:
    def provide(_readonly: ReadonlyContext) -> str:
        if node == "router":
            # The router needs the message and the last exchange, not the live state or the
            # whole conversation: a short prompt keeps the cheapest call cheap.
            return fill(load("router"), _values(ctx))
        return render(node, _values(ctx))

    return provide


def build_officer_workflow(
    officer: OfficerContext, model: Any, *, callbacks: dict[str, Any], armor: Any
) -> Workflow:
    max_rounds = max(1, get_settings().officer_max_loop_iterations)
    lookups = build_lookup_tools(officer)

    def agent(name: str, prompt: str, tools: list[Any]) -> LlmAgent:
        return LlmAgent(
            name=name,
            model=model,
            instruction=_instruction(officer, prompt),
            tools=tools,
            # The conversation reaches each node through its instruction; the node's own
            # input is only the officer's message (and the verifier's notes on a retry).
            include_contents="none",
            **(callbacks if tools else {}),
        )

    router = agent("officer_router", "router", [])
    drafting = agent("drafting_node", "drafting_node", [*lookups, *build_draft_tools(officer)])
    lookup = agent("lookup_node", "lookup_node", lookups)
    chat = agent("chat_node", "chat_node", [])
    verifier = agent("officer_verifier", "verifier_node", [])

    async def screen_input(ctx: Context, node_input: Any) -> str:
        verdict = check_officer_input(officer.text)
        if verdict.allowed:
            verdict = await armor.check_prompt(officer.text)
        if not verdict.allowed:
            officer.step("guardrail.input", status="error")
            officer.refusal_category = verdict.category or "prompt_injection"
            ctx.route = "blocked"
            return ""
        ctx.route = "ok"
        return officer.text

    def refuse(ctx: Context, node_input: Any) -> str:
        officer.reply = refusal(officer.language, officer.refusal_category)
        return officer.reply

    def route_message(ctx: Context, node_input: Any) -> str:
        words = str(node_input or "").strip().lower().strip("`'\".").split()
        first = words[0] if words else ""
        # Anything but a clean answer goes to the fixed out-of-scope reply, never to a model.
        officer.route = first if first in ROUTES else "other"
        officer.step(f"router.{officer.route}")
        ctx.route = officer.route
        return officer.text

    def out_of_scope(ctx: Context, node_input: Any) -> str:
        officer.step("guardrail.scope", status="error")
        officer.reply = refusal(officer.language, "out_of_scope")
        return officer.reply

    def hand_to_verifier(ctx: Context, node_input: Any) -> str:
        officer.reply = str(node_input or "").strip()
        if needs_verifier(officer.reply, route=officer.route, draft_touched=officer.draft_touched):
            ctx.route = "verify"
            return f"Reply to check:\n{officer.reply}"
        ctx.route = "skip"
        return officer.reply

    def review(ctx: Context, node_input: Any) -> str:
        officer.rounds += 1
        verdict = str(node_input or "").strip()
        approved = verdict.upper().startswith("APPROVED")
        if approved or officer.rounds >= max_rounds:
            officer.step("verifier.approved" if approved else "verifier.limit")
            ctx.route = "done"
            return officer.reply
        officer.step("verifier.fix")
        ctx.route = f"fix_{officer.route}"
        notes = verdict.removeprefix("FIX:").strip()
        return f"{officer.text}\n\nYour last reply was:\n{officer.reply}\n\nFix this: {notes}"

    async def screen_output(ctx: Context, node_input: Any) -> str:
        reply = clean_reply(str(node_input or ""))
        problem = screen_reply(reply, officer.route)
        if problem:
            officer.step("guardrail.output", problem, status="error")
            reply = refusal(officer.language, "out_of_scope")
        elif reply:
            screened = await armor.check_response(reply)
            if not screened.allowed:
                officer.step("guardrail.output", status="error")
                reply = refusal(officer.language, "model_armor")
        officer.reply = reply
        return reply

    return Workflow(
        name="officer_workflow",
        edges=[
            ("START", screen_input),
            (screen_input, {"blocked": refuse, "ok": router}),
            (router, route_message),
            (
                route_message,
                {"draft": drafting, "lookup": lookup, "chat": chat, "other": out_of_scope},
            ),
            (drafting, hand_to_verifier),
            (lookup, hand_to_verifier),
            (chat, hand_to_verifier),
            (hand_to_verifier, {"verify": verifier, "skip": screen_output}),
            (verifier, review),
            (
                review,
                {
                    "fix_draft": drafting,
                    "fix_lookup": lookup,
                    "fix_chat": chat,
                    "done": screen_output,
                },
            ),
        ],
    )
