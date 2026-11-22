from urllib.parse import urlparse

from ceylongate_core import Settings, get_settings, resolve_adk_model
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import LlmAgent
from starlette.applications import Starlette

from agents_gov.agents.mcp import WSO2AgentTokenProvider, build_mcp_toolset


def build_immigration_agent(
    bearer_token: str | None = None,
    settings: Settings | None = None,
) -> LlmAgent:
    active_settings = settings or get_settings()
    mcp_url = f"{active_settings.gov_mcp_gateway_url.rstrip('/')}/mcp/internal/"

    header_provider = None
    if (
        bearer_token is None
        and active_settings.resolved_wso2_issuer
        and active_settings.wso2_gov_immigration_agent_id
        and active_settings.wso2_gov_immigration_agent_secret
    ):
        header_provider = WSO2AgentTokenProvider(
            token_url=active_settings.resolved_wso2_issuer,
            client_id=active_settings.wso2_gov_immigration_agent_id,
            client_secret=active_settings.wso2_gov_immigration_agent_secret,
            scope="mcp:check_eta",
            resource=active_settings.wso2_internal_audience,
        )

    toolset = build_mcp_toolset(
        mcp_url,
        bearer_token=bearer_token,
        tool_filter=["check_eta_status"],
        header_provider=header_provider,
    )
    return LlmAgent(
        model=resolve_adk_model("gov", active_settings),
        name="gov_immigration_agent",
        description=(
            "Sovereign Sri Lanka Department of Immigration & Emigration A2A agent "
            "for ETA and visa eligibility verification."
        ),
        instruction=(
            "You are the sovereign Sri Lanka Department of Immigration & Emigration agent. "
            "Use check_eta_status to verify whether a traveler holds a valid ETA. "
            "Return only minimal eligibility verdicts and required next steps; never expose "
            "bulk citizen databases or unrelated passenger PII."
        ),
        tools=[toolset],
    )


def create_immigration_a2a_app(settings: Settings | None = None) -> Starlette:
    active_settings = settings or get_settings()
    parsed = urlparse(active_settings.agents_gov_url)
    agent = build_immigration_agent(settings=active_settings)
    return to_a2a(
        agent,
        host=parsed.hostname or "localhost",
        port=parsed.port or active_settings.agents_gov_port,
        protocol=parsed.scheme or "http",
        rpc_path="a2a/immigration",
    )
