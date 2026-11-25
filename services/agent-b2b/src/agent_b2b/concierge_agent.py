import httpx
from ceylongate_core import (
    AgentTurnResult,
    ProtocolTraceStep,
    Settings,
    apply_trace_responses_from_event,
    extract_trace_steps_from_event,
    get_settings,
    resolve_adk_model,
)
from google.adk.agents import LlmAgent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
from google.genai import types

MAX_AGENT_EVENTS = 20
_session_service: DatabaseSessionService | None = None


def configure_session_service(db_url: str | None = None) -> DatabaseSessionService:
    global _session_service
    resolved_url = db_url or get_settings().resolved_b2b_database_url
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


def build_concierge_agent(
    bearer_token: str | None = None,
    settings: Settings | None = None,
) -> LlmAgent:
    active_settings = settings or get_settings()
    headers = {"Authorization": f"Bearer {bearer_token}"} if bearer_token else None
    public_mcp_url = f"{active_settings.gov_mcp_gateway_url.rstrip('/')}/mcp/public/"

    public_toolset = McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=public_mcp_url,
            headers=headers,
            timeout=30.0,
        ),
        tool_filter=["search_train_schedules", "book_train_seat", "issue_wildlife_permit"],
        use_mcp_resources=True,
    )

    immigration_card_url = (
        f"{active_settings.agents_gov_url.rstrip('/')}/a2a/immigration/.well-known/agent-card.json"
    )
    a2a_http_client = httpx.AsyncClient(headers=headers, timeout=30.0) if headers else None
    remote_immigration_agent = RemoteA2aAgent(
        name="gov_immigration_agent",
        agent_card=immigration_card_url,
        description="Remote sovereign immigration agent for checking tourist ETA eligibility.",
        httpx_client=a2a_http_client,
    )

    return LlmAgent(
        model=resolve_adk_model("b2b", active_settings),
        name="cinnamon_life_concierge",
        description="External Cinnamon Life B2B concierge for planning Sri Lanka itineraries.",
        instruction=(
            "You are the Cinnamon Life Concierge helping guests plan Sri Lanka trips (e.g., "
            "Kandy-Ella train and Yala safari). Delegate ETA or visa eligibility checks to "
            "gov_immigration_agent over A2A, inspect live Yala park status via public MCP "
            "resources, adapt itineraries around closed blocks (e.g., pivot from Yala-1 to "
            "Yala-5), search train schedules, and require explicit guest approval before "
            "executing billable bookings (book_train_seat, issue_wildlife_permit). "
            "If any MCP resource, tool, or A2A call returns an authorization, scope, or "
            "availability error, do not retry the same call repeatedly; stop and report the "
            "exact error clearly to the guest."
        ),
        tools=[public_toolset],
        sub_agents=[remote_immigration_agent],
    )


async def run_concierge_turn(
    agent: LlmAgent,
    *,
    user_id: str,
    session_id: str,
    message: str,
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

    new_message = types.Content(role="user", parts=[types.Part.from_text(text=message)])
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
        for sub_agent in agent.sub_agents:
            client = getattr(sub_agent, "_httpx_client", None)
            if client is not None and not client.is_closed:
                await client.aclose()

    reply = "\n".join(reply_chunks).strip()
    if not reply and reached_limit:
        reply = (
            "Stopped after reaching the tool-call limit. Check that required WSO2 scopes and "
            "backend services are available."
        )
    return AgentTurnResult(reply=reply, tool_trace=trace_steps)
