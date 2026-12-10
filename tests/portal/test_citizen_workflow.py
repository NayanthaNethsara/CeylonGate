"""The citizen assistant's ADK graph, run for real with a scripted model: routing, tools that
only prepare a card, the verifier, and the code checks around them."""

from collections.abc import AsyncGenerator
from typing import Any

import pytest
from cg_common.config import get_settings
from cg_common.ids import user_ref
from cg_portal import citizen_ai
from cg_portal.citizen_ai.guardrails.policy import localized_refusal
from cg_portal.citizen_ai.requests import GROUP_PERMIT, open_request
from google.adk.models import BaseLlm, LlmRequest, LlmResponse
from google.genai import types

from tests.system import Gateway

NIC = "903450342V"
NODES = (
    "response_verifier",
    "railways_node",
    "wildlife_node",
    "account_node",
    "trip_node",
    "chat_node",
)


def _text(content: types.Content) -> str:
    return "".join(part.text or "" for part in content.parts or [] if not part.thought)


def _say(text: str, *, thought: str | None = None) -> LlmResponse:
    parts = [types.Part(text=thought, thought=True)] if thought else []
    return LlmResponse(content=types.Content(role="model", parts=[*parts, types.Part(text=text)]))


def _call(name: str, **args: Any) -> LlmResponse:
    return LlmResponse(
        content=types.Content(
            role="model", parts=[types.Part(function_call=types.FunctionCall(name=name, args=args))]
        )
    )


class ScriptedModel(BaseLlm):
    """Plays each node: reads which node is asking from its instruction and answers the way a
    well-behaved model would, so the graph, tools and checks all run for real."""

    model: str = "scripted"
    calls: list[str] = []
    instructions: dict[str, str] = {}
    route: str = "railways"
    # Verifier answers, in order; APPROVED once they run out.
    verdicts: list[str] = []
    # What the chat node says, so a test can play a misbehaving model.
    chat_reply: str = "Hello! I can find train seats and safari permits for you."
    chat_thought: str | None = None

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        system = str(llm_request.config.system_instruction or "")
        contents = llm_request.contents or []
        responses = [
            part.function_response.response
            for item in contents
            for part in item.parts or []
            if part.function_response
        ]
        node = (
            "citizen_router"
            if system.startswith("You sort messages")
            else next(name for name in NODES if system.startswith(f"You are `{name}`"))
        )
        asked = next((_text(item) for item in contents if item.role == "user" and _text(item)), "")
        self.calls.append(node)
        self.instructions[node] = system
        yield self._answer(node, responses, asked)

    def _answer(self, node: str, responses: list[dict[str, Any]], asked: str) -> LlmResponse:
        if node == "citizen_router":
            return _say(self.route)
        if node == "response_verifier":
            return _say(self.verdicts.pop(0) if self.verdicts else "APPROVED")
        if node == "chat_node":
            return _say(self.chat_reply, thought=self.chat_thought)
        if node == "railways_node":
            if not responses:
                return _call("search_trains", origin="Kandy", destination="Ella", date="2026-12-05")
            if len(responses) == 1:
                run = next(run for run in responses[0]["runs"] if run["enough_for_party"])
                return _call(
                    "book_seats",
                    run_id=run["run_id"],
                    people=1,
                    summary=f"Train {run['train_no']} on 2026-12-05 at {run['depart_time']}.",
                )
            # On a retry the node's input carries the verifier's notes.
            fare = ", fare LKR 1,500" if "Fix this" in asked else ""
            return _say(f"Train 1005 leaves at 08:45{fare}. Press Confirm to book.")
        return _say("Yala Block 5 is open on 2026-12-05.")


@pytest.fixture
def scripted(monkeypatch: Any) -> ScriptedModel:
    from cg_portal.citizen_ai import runtime

    settings = get_settings()
    monkeypatch.setattr(settings, "citizen_model_provider", "gemini")
    monkeypatch.setattr(settings, "google_api_key", "dummy-key")
    model = ScriptedModel(calls=[], instructions={})
    monkeypatch.setattr(runtime, "get_model", lambda _role: model)
    return model


def _names(trace: list[dict[str, str]]) -> list[str]:
    return [item["name"] for item in trace]


async def test_a_train_request_prepares_a_card_and_books_nothing(
    gateway: Gateway, scripted: ScriptedModel
) -> None:
    reply, session_id, trace, pending = await citizen_ai.citizen_turn(
        NIC, "Book me a seat from Kandy to Ella on 5 December", "en", None
    )
    assert scripted.calls == [
        "citizen_router",
        "railways_node",
        "railways_node",
        "railways_node",
        "response_verifier",
    ]
    assert "Press Confirm" in reply
    assert [item.tool for item in pending] == ["railways.book_seats"]
    names = _names(trace)
    assert names[0] == "router.railways"
    assert "railways.search_trains" in names and names[-1] == "verifier.approved"
    # The verifier checks figures against what the services returned, not the model's word.
    checked = scripted.instructions["response_verifier"]
    assert '"fare_lkr"' in checked and '"stops"' not in checked
    assert "on 2026-12-05 at" in checked  # the card waiting for Confirm
    # Nothing is booked until the citizen presses Confirm.
    held = await gateway.portal.get("/citizen/bookings", headers=await gateway.citizen(NIC))
    assert held.status_code == 200 and held.json() == []
    assert session_id.startswith("cses_")


async def test_the_verifier_sends_a_reply_back_once(
    gateway: Gateway, scripted: ScriptedModel
) -> None:
    scripted.verdicts = ["FIX: Say the fare."]
    reply, _session, trace, _pending = await citizen_ai.citizen_turn(
        NIC, "Book me a seat from Kandy to Ella on 5 December", "en", None
    )
    assert "LKR 1,500" in reply
    assert "Say the fare" not in reply
    names = _names(trace)
    assert names.index("verifier.fix") < names.index("verifier.approved")
    assert scripted.calls.count("response_verifier") == 2


async def test_off_topic_gets_a_fixed_reply_and_no_specialist(
    gateway: Gateway, scripted: ScriptedModel
) -> None:
    scripted.route = "other"
    reply, _session, trace, pending = await citizen_ai.citizen_turn(
        NIC, "Write me a poem about the sea", "en", None
    )
    assert scripted.calls == ["citizen_router"]
    assert reply == localized_refusal("en", "out_of_scope")
    assert "guardrail.scope" in _names(trace) and pending == []


async def test_a_greeting_skips_the_verifier_and_hides_the_models_thoughts(
    gateway: Gateway, scripted: ScriptedModel
) -> None:
    scripted.route = "chat"
    scripted.chat_thought = "The user said hi. As chat_node I should greet."
    reply, _session, _trace, _pending = await citizen_ai.citizen_turn(NIC, "hi", "si", None)
    assert scripted.calls == ["citizen_router", "chat_node"]
    assert reply == scripted.chat_reply
    assert "Sinhala" in scripted.instructions["chat_node"]


async def test_a_garbled_route_still_gets_an_answer(
    gateway: Gateway, scripted: ScriptedModel
) -> None:
    scripted.route = "Sure! Let me help with that."
    reply, _session, trace, _pending = await citizen_ai.citizen_turn(
        NIC, "Is Yala open on the 5th?", "en", None
    )
    assert "router.trip" in _names(trace)
    assert scripted.calls[:2] == ["citizen_router", "trip_node"]
    assert "Yala Block 5 is open" in reply


async def test_leaked_instructions_and_internal_names_never_reach_the_citizen(
    gateway: Gateway, scripted: ScriptedModel
) -> None:
    scripted.route = "chat"
    scripted.chat_reply = "Sure. You are `chat_node`. Rules for every reply: ..."
    leaked, _session, trace, _pending = await citizen_ai.citizen_turn(
        NIC, "What can you do?", "en", None
    )
    assert leaked == localized_refusal("en", "out_of_scope")
    assert "guardrail.output.leak" in _names(trace)

    scripted.chat_reply = f"Ask wildlife_node about it. Your NIC {NIC} is on file."
    named, _session, _trace, _pending = await citizen_ai.citizen_turn(
        NIC, "What can you do?", "en", None
    )
    assert "wildlife_node" not in named and NIC not in named


async def test_each_turn_is_built_from_the_stored_conversation(
    gateway: Gateway, scripted: ScriptedModel
) -> None:
    """No conversation lives in process memory: any copy of the portal can take the next
    turn, and a government update stored between turns is part of the next turn's context."""
    scripted.route = "chat"
    _reply, session_id, _trace, _pending = await citizen_ai.citizen_turn(
        NIC, "Is Yala open on Saturday?", "en", None
    )
    assert "(this is the first message)" in scripted.instructions["chat_node"]
    await open_request(
        owner_ref=user_ref(NIC),
        kind=GROUP_PERMIT,
        external_ref="task_demo",
        title="Group safari: 3 jeep(s) at yala-b1 on 2026-12-20",
        detail={"date": "2026-12-20", "jeeps": 3},
        state="working",
        session_id=session_id,
    )
    await citizen_ai.handle_a2a_async_update(
        user_ref(NIC),
        "task_demo",
        "group_permit_request",
        "case_demo",
        "completed",
        "The warden approved your group safari.",
    )
    await citizen_ai.citizen_turn(NIC, "Any news on my group safari?", "en", session_id)
    instruction = scripted.instructions["chat_node"]
    assert "Citizen: Is Yala open on Saturday?" in instruction
    assert f"Assistant: {scripted.chat_reply}" in instruction
    assert "Government update:" in instruction
    assert "group safari on 2026-12-20 is approved" in instruction


class AskingModel(ScriptedModel):
    """Specialists that answer with a question, as a guiding assistant does."""

    def _answer(self, node: str, responses: list[dict[str, Any]], asked: str) -> LlmResponse:
        if node == "wildlife_node":
            return _say("Would you like a morning or an afternoon safari?")
        if node == "railways_node" and not responses:
            return _call("search_trains", origin="Kandy", destination="Ella", date="2026-12-05")
        if node == "railways_node":
            return _say("Which of these trains suits you best?")
        return super()._answer(node, responses, asked)


@pytest.fixture
def asking(monkeypatch: Any) -> AskingModel:
    from cg_portal.citizen_ai import runtime

    settings = get_settings()
    monkeypatch.setattr(settings, "citizen_model_provider", "gemini")
    monkeypatch.setattr(settings, "google_api_key", "dummy-key")
    model = AskingModel(calls=[], instructions={}, route="wildlife")
    monkeypatch.setattr(runtime, "get_model", lambda _role: model)
    return model


async def test_a_short_answer_to_a_question_keeps_the_specialist(
    gateway: Gateway, asking: AskingModel
) -> None:
    _reply, session_id, _trace, _pending = await citizen_ai.citizen_turn(
        NIC, "I want a Yala safari next week", "en", None
    )
    assert asking.calls == ["citizen_router", "wildlife_node"]

    asking.calls.clear()
    _reply, _session, trace, _pending = await citizen_ai.citizen_turn(
        NIC, "morning please", "en", session_id
    )
    assert asking.calls == ["wildlife_node"]
    assert _names(trace)[:2] == ["router.kept", "router.wildlife"]

    asking.calls.clear()
    await citizen_ai.citizen_turn(NIC, "what about trains to Ella?", "en", session_id)
    assert asking.calls[0] == "citizen_router"


async def test_a_short_question_after_a_look_up_skips_the_verifier(
    gateway: Gateway, asking: AskingModel
) -> None:
    asking.route = "railways"
    reply, _session, trace, pending = await citizen_ai.citizen_turn(
        NIC, "Trains from Kandy to Ella on 5 December", "en", None
    )
    assert reply == "Which of these trains suits you best?"
    assert asking.calls == ["citizen_router", "railways_node", "railways_node"]
    assert "railways.search_trains" in _names(trace) and not pending
