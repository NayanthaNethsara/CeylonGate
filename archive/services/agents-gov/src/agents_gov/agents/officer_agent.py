from ceylongate_core import Settings, get_settings, resolve_adk_model
from google.adk.agents import LlmAgent

from agents_gov.agents.mcp import build_mcp_toolset


def build_officer_agent(
    bearer_token: str | None = None,
    settings: Settings | None = None,
) -> LlmAgent:
    active_settings = settings or get_settings()
    mcp_url = f"{active_settings.gov_mcp_gateway_url.rstrip('/')}/mcp/internal/"
    toolset = build_mcp_toolset(
        mcp_url,
        bearer_token=bearer_token,
        tool_filter=["update_park_block_status"],
    )
    return LlmAgent(
        model=resolve_adk_model("gov", active_settings),
        name="gov_officer_publisher_agent",
        description="Plain-language operational state publisher for Sri Lankan public officers.",
        instruction=(
            "You assist authorized Sri Lankan government officers in publishing live operational "
            "changes in plain language. Parse park block closures or reopenings (e.g., Yala-1, "
            "Yala-2, Yala-5), call update_park_block_status with OPEN or CLOSED, reason, and "
            "reopens_at when provided, and confirm the updated live status concisely."
        ),
        tools=[toolset],
    )
