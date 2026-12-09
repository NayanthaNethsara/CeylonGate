import logging

from cg_common.config import get_settings
from cg_common.errors import CGError
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from cg_portal.citizen_ai.guardrails import build_safety_client
from cg_portal.citizen_ai.model import get_model
from cg_portal.officer_ai.context import OfficerContext
from cg_portal.officer_ai.guardrails import build_callbacks
from cg_portal.officer_ai.nodes import build_officer_workflow
from cg_portal.services.field_changes import OfficerTurn, OfficerTurnInput

logger = logging.getLogger(__name__)

APP_NAME = "ceylongate-officer"
UNAVAILABLE = (
    "The field assistant is unavailable. Use the park or train dashboard to make the change "
    "by hand."
)
FALLBACKS: dict[str, dict[str, str]] = {
    "drafted": {
        "en": "I updated the draft below. Check it and confirm to publish.",
        "si": "මම පහත කෙටුම්පත යාවත්කාලීන කළෙමි. එය පරීක්ෂා කර ප්‍රකාශයට පත් කිරීමට තහවුරු කරන්න.",
        "ta": "கீழே உள்ள வரைவைப் புதுப்பித்தேன். சரிபார்த்து வெளியிட உறுதிப்படுத்தவும்.",
    },
    "empty": {
        "en": "I could not answer that. Please rephrase it.",
        "si": "මට එයට පිළිතුරු දිය නොහැකි විය. කරුණාකර වෙනත් ආකාරයකින් අසන්න.",
        "ta": "அதற்குப் பதிலளிக்க முடியவில்லை. தயவுசெய்து மாற்றிக் கேளுங்கள்.",
    },
}


def _model_configured() -> bool:
    settings = get_settings()
    provider = settings.model_provider("OFFICER")
    if provider == "gemini":
        return bool(settings.google_api_key)
    return bool(settings.model_url("OFFICER"))


async def officer_turn(turn: OfficerTurnInput) -> OfficerTurn:
    """Run one officer message through the workflow graph. Returns the reply and the draft as
    the tools left it; the caller stores both. The ADK session lives for this turn only: the
    conversation comes from the database, so any portal instance can take the next message."""
    if not _model_configured():
        raise CGError("SERVICE_UNAVAILABLE", UNAVAILABLE)
    ctx = OfficerContext.from_turn(turn)
    workflow = build_officer_workflow(
        ctx, get_model("OFFICER"), callbacks=build_callbacks(ctx), armor=build_safety_client()
    )
    user_id = turn.grant.staff.id
    session_id = turn.conversation_id or "new"
    sessions = InMemorySessionService()
    await sessions.create_session(app_name=APP_NAME, user_id=user_id, session_id=session_id)
    runner = Runner(node=workflow, app_name=APP_NAME, session_service=sessions)
    try:
        async for _event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=types.Content(role="user", parts=[types.Part(text=turn.text)]),
        ):
            pass
    except Exception as error:
        logger.exception("Officer assistant turn failed for %s", user_id)
        raise CGError("SERVICE_UNAVAILABLE", UNAVAILABLE) from error

    reply = ctx.reply
    if not reply:
        kind = "drafted" if ctx.draft_touched and ctx.draft else "empty"
        reply = FALLBACKS[kind].get(turn.language, FALLBACKS[kind]["en"])
    blocked = any(step["tool"] == "guardrail.input" for step in ctx.steps)
    return OfficerTurn(
        reply=reply,
        changes=list(ctx.draft.values()) if ctx.draft_touched and not blocked else None,
        steps=ctx.steps,
    )
