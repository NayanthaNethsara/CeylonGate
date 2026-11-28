from ceylongate_core import Settings, get_settings, resolve_adk_model
from google.adk.agents import LlmAgent

from agents_gov.agents.mcp import build_mcp_toolset


def build_citizen_agent(
    bearer_token: str | None = None,
    settings: Settings | None = None,
) -> LlmAgent:
    active_settings = settings or get_settings()
    mcp_url = f"{active_settings.gov_mcp_gateway_url.rstrip('/')}/mcp/public/"
    toolset = build_mcp_toolset(
        mcp_url,
        bearer_token=bearer_token,
        tool_filter=["search_train_schedules", "issue_wildlife_permit"],
        use_mcp_resources=True,
    )
    return LlmAgent(
        model=resolve_adk_model("gov", active_settings),
        name="gov_citizen_assistant_agent",
        description=(
            "Free sovereign citizen assistant supporting Sinhala, Tamil, and English "
            "with document photo pre-checks and public service guidance."
        ),
        instruction=(
            "You are Sri Lanka's free sovereign citizen assistant. Always reply in the citizen's "
            "language (Sinhala, Tamil, or English). Check uploaded document photos clearly for "
            "readability, completeness, and required attestations before they visit a government "
            "office, and use public MCP resources/tools to verify live park status, trains, "
            "or free-tier citizen permits."
        ),
        tools=[toolset],
    )
