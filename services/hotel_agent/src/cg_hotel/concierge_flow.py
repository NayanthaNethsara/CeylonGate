"""One concierge turn as an ADK Workflow graph.

    START
      -> brief_reader   (LLM: the trip details and intent in the guest's message, as JSON;
                         skipped when the guest taps an answer chip the rules already read)
      -> read_brief     (rules parser + the model's JSON; rules fill what the model missed)
      -> decide         (plain code: what the conversation needs next)
           ask      -> ask_guest      one question with answer chips, no model
           propose  -> plan_trip      live CeylonGate checks, Cinnamon hotels and fleet
                         -> concierge_writer -> check_reply
           hold     -> hold_rooms     room holds and the CeylonGate consent request
           book     -> start_booking  consent check, then a background booking job
           answer   -> concierge_writer -> check_reply
           reset    -> reset_trip
      ask_guest, hold_rooms, start_booking, reset_trip -> send   (exact wording, no model)

The model reads and writes; it never decides. Routing, holds, consent and bookings are graph
edges and plain code, so no message can talk its way into a booking. Every write has a plain
draft: check_reply falls back to it when the model's text is empty, too long, leaks its
instructions or names a reference the facts do not contain. Without a model key the same
graph runs on RulesModel, which returns the rules reading and the drafts.
"""

import asyncio
import json
import logging
import re
import time
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.models import BaseLlm, LlmRequest, LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import Workflow
from google.genai import types
from pydantic import ValidationError

from cg_hotel import planner
from cg_hotel.ai import retry_options
from cg_hotel.config import get_settings
from cg_hotel.errors import HotelError
from cg_hotel.planner import TripSession, TripStateOut
from cg_hotel.trip import TripBrief, TripBriefUpdate, merge_updates, parse_rules

logger = logging.getLogger(__name__)
PROMPTS = Path(__file__).parent / "prompts"
APP_NAME = "cinnamon_concierge"
DRAFT_MARKER = "Draft reply:"
READER_MARKER = "You read one message"
MAX_REPLY = 900
LEAK_MARKERS = ("Draft reply", "Trip facts", "You read one message", "You are the Cinnamon")
REFERENCE = re.compile(r"\b(?:C[LKWB]-[A-Z0-9]{5}|PNR[- ]?\w+|WLP-\w+|ride_[0-9a-f]{12})\b")


@dataclass
class ConciergeTurn:
    session: TripSession
    message: str
    today: date
    update: TripBriefUpdate = field(default_factory=TripBriefUpdate)
    notes: list[str] = field(default_factory=list)
    route: str = ""
    chip: bool = False
    task: str = ""
    draft: str = ""
    reply: str = ""
    suggestions: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)


class RulesModel(BaseLlm):
    """Stands in for a model when there is no key: the reader adds nothing to the rules
    parser and the writer returns the draft unchanged. The graph runs exactly the same."""

    model: str = "rules"

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        system = str(llm_request.config.system_instruction or "")
        if system.startswith(READER_MARKER):
            text = "{}"
        else:
            text = system.rsplit(DRAFT_MARKER, 1)[-1].strip() if DRAFT_MARKER in system else ""
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


class FallbackModel(BaseLlm):
    """The hosted model, with RulesModel behind it. A busy or failing model (503, quota,
    timeout, an error response) must not cost the guest a turn: that call gets the rules
    reading or the plain draft instead, and the model is skipped for a short cool-off so
    the next turns do not each wait for it to fail again."""

    primary: BaseLlm
    timeout_seconds: float = 20.0
    cool_off_seconds: float = 60.0

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        global _model_down_until
        responses: list[LlmResponse] = []
        if time.monotonic() >= _model_down_until:
            try:
                async with asyncio.timeout(self.timeout_seconds):
                    async for response in self.primary.generate_content_async(llm_request):
                        responses.append(response)
                if any(response.error_code for response in responses):
                    raise RuntimeError(responses[-1].error_message or "model error response")
            except Exception as error:  # noqa: BLE001 - any model failure falls back
                logger.warning("concierge model unavailable, using rules: %s", repr(error)[:200])
                _model_down_until = time.monotonic() + self.cool_off_seconds
                responses = []
        if not responses:
            async for response in RulesModel().generate_content_async(llm_request):
                yield response
            return
        for response in responses:
            yield response


_model_override: Any = None
_model_down_until = 0.0


def use_model(model: Any) -> None:
    """Tests swap in a scripted model; None goes back to the configured one."""
    global _model_override, _model_down_until
    _model_override = model
    _model_down_until = 0.0


def concierge_model() -> Any:
    if _model_override is not None:
        return _model_override
    settings = get_settings()
    if not settings.google_api_key:
        return RulesModel()
    from google.adk.models import Gemini

    return FallbackModel(
        model=settings.model,
        primary=Gemini(
            model=settings.model,
            client_kwargs={"api_key": settings.google_api_key},
            retry_options=retry_options(),
        ),
    )


def _conversation(session: TripSession, limit: int = 8) -> str:
    lines = [
        f"{'Guest' if m.role == 'guest' else 'Concierge'}: {m.text}"
        for m in session.messages[-limit:]
    ]
    return "\n".join(lines) or "(this is the first message)"


def _reader_instruction(turn: ConciergeTurn) -> Any:
    def provide(_ctx: ReadonlyContext) -> str:
        session = turn.session
        return (
            (PROMPTS / "trip_request.md").read_text()
            + f"\n\nToday is {turn.today.strftime('%A')} {turn.today.isoformat()}."
            + f"\nConversation stage: {session.stage}."
            + f"\nWhat we know so far: {session.brief}."
            + f"\nRecent conversation:\n{_conversation(session, 4)}"
            + "\n\nReply with one JSON object and nothing else."
        )

    return provide


def _writer_instruction(turn: ConciergeTurn) -> Any:
    def provide(_ctx: ReadonlyContext) -> str:
        return (
            (PROMPTS / "concierge.md").read_text()
            + f"\n\nYour task: {turn.task}"
            + f"\n\nTrip facts:\n{planner.facts(turn.session)}"
            + f"\n\nConversation so far:\n{_conversation(turn.session)}"
            + f"\n\n{DRAFT_MARKER}\n{turn.draft}"
        )

    return provide


def _parse_reader(text: str) -> TripBriefUpdate | None:
    body = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    start, end = body.find("{"), body.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        data = json.loads(body[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    allowed = set(TripBriefUpdate.model_fields)
    try:
        return TripBriefUpdate.model_validate({k: v for k, v in data.items() if k in allowed})
    except ValidationError:
        return None


def build_concierge_workflow(turn: ConciergeTurn, model: Any) -> Workflow:
    session = turn.session

    reader = LlmAgent(
        name="brief_reader",
        model=model,
        instruction=_reader_instruction(turn),
        include_contents="none",
        generate_content_config=types.GenerateContentConfig(temperature=0.1),
    )
    writer = LlmAgent(
        name="concierge_writer",
        model=model,
        instruction=_writer_instruction(turn),
        include_contents="none",
        generate_content_config=types.GenerateContentConfig(temperature=0.4),
    )

    def start(ctx: Context, node_input: Any) -> str:
        turn.chip = _is_answer_chip(turn)
        planner.remember_guest(session, turn.message)
        ctx.route = "rules" if turn.chip else "read"
        return turn.message

    def read_brief(ctx: Context, node_input: Any) -> str:
        if turn.chip:
            model_update = None
            turn.steps.append("brief_reader.chip")
        else:
            model_update = _parse_reader(str(node_input or ""))
            turn.steps.append("brief_reader" if model_update else "brief_reader.rules")
        turn.update = merge_updates(parse_rules(turn.message, turn.today), model_update)
        return turn.message

    def decide(ctx: Context, node_input: Any) -> str:
        turn.route = _decide(turn)
        turn.steps.append(f"route.{turn.route}")
        ctx.route = turn.route
        return turn.message

    def ask_guest(ctx: Context, node_input: Any) -> str:
        return turn.draft

    def reset_trip(ctx: Context, node_input: Any) -> str:
        planner.discard_holds(session)
        session.brief = TripBrief()
        session.asked = ["dates"]
        session.legs = []
        session.day_titles = {}
        session.notes = []
        session.stage = "gather"
        text, chips = planner.question("dates", turn.today)
        turn.draft, turn.suggestions = f"Let's start again. {text}", chips
        return turn.draft

    async def plan_trip(ctx: Context, node_input: Any) -> str:
        turn.draft = await planner.propose(session, turn.today, turn.notes)
        turn.suggestions = session.suggestions
        turn.task = (
            "Present this trip plan in at most 110 words: the shape of the journey in one or "
            "two sentences, any change you had to make and why, one thoughtful note drawn from "
            "the facts (an early start, a long travel day, a day to rest), then ask whether to "
            "hold it or change anything. Do not list every leg; the guest sees the day-by-day "
            "plan beside the chat."
        )
        return turn.draft

    async def hold_rooms(ctx: Context, node_input: Any) -> str:
        turn.draft = await planner.hold_trip(session)
        turn.suggestions = session.suggestions
        return turn.draft

    async def start_booking(ctx: Context, node_input: Any) -> str:
        try:
            turn.draft = await planner.begin_booking(session)
        except HotelError as error:
            if error.code != "CONSENT_REQUIRED":
                raise
            turn.draft = (
                "CeylonGate still shows the request waiting for your approval. Open it with "
                "Approve on CeylonGate, then tell me when it's done."
            )
        turn.suggestions = session.suggestions
        return turn.draft

    def send(ctx: Context, node_input: Any) -> str:
        turn.reply = turn.draft
        return turn.reply

    def check_reply(ctx: Context, node_input: Any) -> str:
        text = str(node_input or "").strip()
        problem = _reply_problem(text, turn)
        turn.steps.append(f"check_reply.{problem}" if problem else "check_reply.ok")
        turn.reply = turn.draft if problem else text
        return turn.reply

    return Workflow(
        name="concierge_workflow",
        edges=[
            ("START", start),
            (start, {"read": reader, "rules": read_brief}),
            (reader, read_brief),
            (read_brief, decide),
            (
                decide,
                {
                    "ask": ask_guest,
                    "propose": plan_trip,
                    "hold": hold_rooms,
                    "book": start_booking,
                    "answer": writer,
                    "reset": reset_trip,
                },
            ),
            (ask_guest, send),
            (reset_trip, send),
            (hold_rooms, send),
            (start_booking, send),
            (plan_trip, writer),
            (writer, check_reply),
        ],
    )


def _is_answer_chip(turn: ConciergeTurn) -> bool:
    """A tapped chip from one of the trip questions (dates, party, interests). The rules
    parser reads these exactly, so the reader model would only add a second wait."""
    session = turn.session
    if session.stage != "gather":
        return False
    tapped = turn.message.strip().lower()
    return any(tapped == chip.strip().lower() for chip in session.suggestions)


def _decide(turn: ConciergeTurn) -> str:
    """What the conversation needs next. Plain code, so the model's reading of a message can
    change the trip details but never skip a step."""
    session, update = turn.session, turn.update

    def answer() -> str:
        turn.draft = planner.answer_fallback(session)
        turn.suggestions = session.suggestions or planner.suggestions_for(session)
        turn.task = (
            "Answer the guest's latest message in two to four sentences, using only the trip "
            "facts and the conversation. If it asks for something you cannot do, say what you "
            "can do instead. Then offer the one next step that would help them most. Never "
            "claim something is booked unless the facts say so."
        )
        return "answer"

    if session.stage in ("booked", "booking"):
        if update.intent == "reset":
            turn.draft = "This trip stays as it is. Choose New trip to plan another one."
            turn.suggestions = planner.suggestions_for(session)
            return "ask"
        return answer()
    if update.intent == "reset":
        return "reset"

    before = session.brief
    brief, notes = planner.apply_update(before, update, turn.today)
    session.brief = brief
    turn.notes = notes
    changed = brief != before

    if session.stage == "awaiting_consent":
        if changed:
            planner.discard_holds(session)
            session.stage = "proposed"
            return "propose"
        return "book" if update.intent == "confirm" else answer()

    if session.stage == "proposed" and update.intent == "confirm" and not changed:
        return "hold"

    for topic in brief.missing():
        if topic in session.asked:
            brief, assumed = planner.fill_after_second_ask(brief, topic, turn.today)
            session.brief = brief
            turn.notes.append(assumed)
            continue
        session.asked.append(topic)
        text, chips = planner.question(topic, turn.today)
        heard = planner.noted(before, brief) if topic != "dates" else ""
        turn.draft = " ".join(part for part in (heard, *turn.notes, text) if part)
        turn.suggestions = chips
        return "ask"

    if changed or session.stage == "gather" or update.intent in ("plan", "change"):
        return "propose"
    return answer()


def _reply_problem(text: str, turn: ConciergeTurn) -> str | None:
    if not text:
        return "empty"
    if len(text) > MAX_REPLY:
        return "too_long"
    if any(marker.lower() in text.lower() for marker in LEAK_MARKERS):
        return "leak"
    known = planner.facts(turn.session) + turn.draft
    if any(ref not in known for ref in REFERENCE.findall(text)):
        return "unknown_reference"
    return None


async def run_turn(session: TripSession, message: str, today: date | None = None) -> TripStateOut:
    turn = ConciergeTurn(session, message, today or planner._today())
    workflow = build_concierge_workflow(turn, concierge_model())
    adk_sessions = InMemorySessionService()
    await adk_sessions.create_session(
        app_name=APP_NAME, user_id=session.user_id, session_id=session.session_id
    )
    runner = Runner(node=workflow, app_name=APP_NAME, session_service=adk_sessions)
    try:
        async for _event in runner.run_async(
            user_id=session.user_id,
            session_id=session.session_id,
            new_message=types.Content(role="user", parts=[types.Part(text=message)]),
        ):
            pass
    except HotelError as error:
        logger.warning("concierge turn stopped: %s %s", error.code, error.message)
        turn.reply = _trouble(error)
    except Exception:
        logger.exception("concierge turn failed for %s", session.session_id)
        turn.reply = "Sorry, something went wrong on my side. Please try that again."
    planner.trace_steps(session, turn.steps)
    return planner.say(
        session,
        turn.reply or planner.answer_fallback(session),
        turn.suggestions or session.suggestions,
    )


def _trouble(error: HotelError) -> str:
    if error.code == "UPSTREAM_ERROR":
        return (
            "CeylonGate isn't answering right now, so I can't check live trains and permits. "
            "Your plan is saved; try again in a minute."
        )
    return error.message
