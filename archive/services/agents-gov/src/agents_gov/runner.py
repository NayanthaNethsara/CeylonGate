from ceylongate_core import (
    AgentTurnResult,
    ProtocolTraceStep,
    apply_trace_responses_from_event,
    extract_trace_steps_from_event,
    get_settings,
)
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.genai import types

MAX_AGENT_EVENTS = 20
_session_service: DatabaseSessionService | None = None


def configure_session_service(db_url: str | None = None) -> DatabaseSessionService:
    global _session_service
    resolved_url = db_url or get_settings().resolved_gov_database_url
    _session_service = DatabaseSessionService(db_url=resolved_url)
    return _session_service


def get_session_service() -> DatabaseSessionService:
    if _session_service is None:
        return configure_session_service()
    return _session_service


async def close_session_service() -> None:
    global _session_service
    if _session_service is not None:
        await _session_service.close()
        _session_service = None


async def run_agent_turn(
    agent: LlmAgent,
    *,
    user_id: str,
    session_id: str,
    message: str,
    image_bytes: bytes | None = None,
    image_mime_type: str | None = None,
) -> AgentTurnResult:
    session_service = get_session_service()
    app_name = agent.name
    existing = await session_service.get_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )
    if existing is None:
        await session_service.create_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session_id,
        )

    parts = [types.Part.from_text(text=message)]
    if image_bytes is not None and image_mime_type:
        parts.append(types.Part.from_bytes(data=image_bytes, mime_type=image_mime_type))
    new_message = types.Content(role="user", parts=parts)

    runner = Runner(agent=agent, app_name=app_name, session_service=session_service)
    reply_chunks: list[str] = []
    trace_steps: list[ProtocolTraceStep] = []
    event_count = 0
    reached_limit = False
    try:
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=new_message,
        ):
            trace_steps.extend(extract_trace_steps_from_event(event))
            apply_trace_responses_from_event(event, trace_steps)
            if event.is_final_response() and event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        reply_chunks.append(part.text)
            event_count += 1
            if event_count >= MAX_AGENT_EVENTS:
                reached_limit = True
                break
    finally:
        await runner.close()

    reply = "\n".join(reply_chunks).strip()
    if not reply and reached_limit:
        reply = (
            "Stopped after reaching the tool-call limit. Check that required WSO2 scopes and "
            "backend services are available."
        )
    return AgentTurnResult(reply=reply, tool_trace=trace_steps)
