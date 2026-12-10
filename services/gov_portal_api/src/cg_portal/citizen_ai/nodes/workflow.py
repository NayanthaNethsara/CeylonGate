"""The citizen assistant as an ADK Workflow graph.

    START
      -> start           a short answer to the last specialist's question keeps that specialist
      -> citizen_router  (LLM, short prompt: railways, wildlife, account, trip, chat or other)
      -> route_message
           railways -> railways_node  train tools
           wildlife -> wildlife_node  park and safari tools, requests
           account  -> account_node   profile, bookings, requests, consents, data log
           trip     -> trip_node      every tool: a train and a safari, or a disruption
           chat     -> chat_node      no tools
           other    -> out_of_scope   fixed reply, no model
      specialist -> hand_to_verifier
           verify -> response_verifier (LLM) -> review
                       fix  -> back to the same specialist with the verifier's notes
                       done -> screen_output
           skip   -> screen_output   (a plain sentence, or one short question, with no card or
                                      figure)
      screen_output: internal names, personal numbers, leaked instructions, an over-long chat
      reply, then the safety service

The citizen's message is screened before the graph runs, so a blocked message never reaches
a model. Routing, the verify loop and the output checks are graph edges and plain code, not
model choices: no message can talk its way past them. Tools that change anything only
prepare a card; nothing happens until the citizen presses Confirm. Instructions are built when
each model call starts, so the verifier sees the cards the specialist has just prepared.
"""

import time
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.agents.context import Context
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.workflow import Workflow

from cg_portal.citizen_ai.guardrails.output import clean_reply, needs_verifier, screen_reply
from cg_portal.citizen_ai.guardrails.policy import localized_refusal
from cg_portal.citizen_ai.nodes.turn import (
    CitizenTurnState,
    calendar_lines,
    history_lines,
    kept_route,
    recent_exchange,
    result_lines,
    today_line,
)
from cg_portal.citizen_ai.prompts import LANGUAGE_NAMES, fill, load, render
from cg_portal.citizen_ai.tools import (
    build_account_tools,
    build_railways_tools,
    build_request_tools,
    build_wildlife_tools,
)

SPECIALISTS = ("railways", "wildlife", "account", "trip", "chat")
ROUTES = (*SPECIALISTS, "other")


def _values(state: CitizenTurnState) -> dict[str, str]:
    tools = state.tools
    return {
        "language_name": LANGUAGE_NAMES.get(state.language, "English"),
        "today": today_line(state),
        "calendar": calendar_lines(state),
        "history": history_lines(state),
        "memory": state.memory or "(none)",
        "requests": state.requests or "(none)",
        "message": state.text,
        "recent": recent_exchange(state),
        "steps": ", ".join(
            item["name"] + ("" if item.get("status", "ok") == "ok" else " (failed)")
            for item in tools.trace
            if item.get("kind") != "workflow"
        )
        or "none",
        "proposals": "; ".join(item.summary for item in tools.pending) or "none",
        "results": result_lines(state),
    }


def _instruction(state: CitizenTurnState, node: str) -> Any:
    def provide(_readonly: ReadonlyContext) -> str:
        if node == "router":
            # The router needs the message and the last exchange, not the whole context: a
            # short prompt keeps the cheapest call cheap.
            return fill(load("router"), _values(state))
        if node == "verifier_node":
            return fill(load("verifier_node"), _values(state))
        return render(node, _values(state))

    return provide


def build_citizen_workflow(
    state: CitizenTurnState,
    model: Any,
    *,
    callbacks: dict[str, Any],
    armor: Any,
    max_rounds: int = 2,
) -> Workflow:
    max_rounds = max(1, max_rounds)
    tools = state.tools
    railways = build_railways_tools(tools)
    wildlife = build_wildlife_tools(tools)
    account = build_account_tools(tools)
    requests = build_request_tools(tools)
    started: dict[str, float] = {}

    def node_started(callback_context: CallbackContext) -> None:
        started[callback_context.agent_name] = time.perf_counter()

    def node_finished(callback_context: CallbackContext) -> None:
        name = callback_context.agent_name
        if name in started:
            state.timings.append((name, round((time.perf_counter() - started.pop(name)) * 1000)))

    def agent(name: str, prompt: str, node_tools: list[Any]) -> LlmAgent:
        return LlmAgent(
            name=name,
            model=model,
            instruction=_instruction(state, prompt),
            tools=node_tools,
            # The conversation reaches each node through its instruction; the node's own input
            # is only the citizen's message (and the verifier's notes on a retry).
            include_contents="none",
            before_agent_callback=node_started,
            after_agent_callback=node_finished,
            **(callbacks if node_tools else {}),
        )

    router = agent("citizen_router", "router", [])
    specialists = {
        "railways": agent("railways_node", "railways_node", railways),
        "wildlife": agent("wildlife_node", "wildlife_node", [*wildlife, *requests]),
        "account": agent("account_node", "account_node", [*account, *requests]),
        "trip": agent("trip_node", "trip_node", [*railways, *wildlife, *account, *requests]),
        "chat": agent("chat_node", "chat_node", []),
    }
    verifier = agent("response_verifier", "verifier_node", [])

    def start(ctx: Context, node_input: Any) -> str:
        kept = kept_route(state)
        if kept:
            # route_message reads the route from its input, as it does from the router's answer.
            state.step("router.kept")
            ctx.route = "keep"
            return kept
        ctx.route = "ask"
        return state.text

    def route_message(ctx: Context, node_input: Any) -> str:
        words = str(node_input or "").strip().lower().strip("`'\".").split()
        first = words[0].strip("`'\".:,") if words else ""
        # A clean "other" gets the fixed reply. Anything the router garbles goes to the trip
        # node, which has every tool: a citizen's vague question still gets answered, and the
        # tools only ever reach the citizen's own records.
        state.route = first if first in ROUTES else "trip"
        state.step(f"router.{state.route}")
        ctx.route = state.route
        return state.text

    def out_of_scope(ctx: Context, node_input: Any) -> str:
        state.step("guardrail.scope", status="error")
        state.reply = localized_refusal(state.language, "out_of_scope")
        return state.reply

    def hand_to_verifier(ctx: Context, node_input: Any) -> str:
        state.reply = str(node_input or "").strip()
        if needs_verifier(
            state.reply, used_tools=tools.tool_calls_count > 0, proposed=bool(tools.pending)
        ):
            ctx.route = "verify"
            return f"Reply to check:\n{state.reply}"
        ctx.route = "skip"
        return state.reply

    def review(ctx: Context, node_input: Any) -> str:
        state.rounds += 1
        verdict = str(node_input or "").strip()
        approved = verdict.upper().startswith("APPROVED")
        if approved or state.rounds >= max_rounds:
            state.step("verifier.approved" if approved else "verifier.limit")
            ctx.route = "done"
            return state.reply
        state.step("verifier.fix")
        ctx.route = f"fix_{state.route}"
        notes = verdict.removeprefix("FIX:").strip()
        return f"{state.text}\n\nYour last reply was:\n{state.reply}\n\nFix this: {notes}"

    async def screen_output(ctx: Context, node_input: Any) -> str:
        reply = clean_reply(str(node_input or ""), tools.vault)
        problem = screen_reply(reply, state.route)
        if problem:
            state.step(f"guardrail.output.{problem}", status="error")
            reply = localized_refusal(state.language, "out_of_scope")
        elif reply:
            screened = await armor.check_response(reply)
            if not screened.allowed:
                state.step("guardrail.output", status="error")
                reply = localized_refusal(state.language, "model_armor")
        state.reply = reply
        return reply

    edges: list[Any] = [
        ("START", start),
        (start, {"ask": router, "keep": route_message}),
        (router, route_message),
        (
            route_message,
            {**{name: specialists[name] for name in SPECIALISTS}, "other": out_of_scope},
        ),
        *[(specialists[name], hand_to_verifier) for name in SPECIALISTS],
        (hand_to_verifier, {"verify": verifier, "skip": screen_output}),
        (verifier, review),
        (
            review,
            {**{f"fix_{name}": specialists[name] for name in SPECIALISTS}, "done": screen_output},
        ),
    ]
    return Workflow(name="citizen_workflow", edges=edges)
