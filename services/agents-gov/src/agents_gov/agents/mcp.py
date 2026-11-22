from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams


def build_mcp_toolset(
    url: str,
    *,
    bearer_token: str | None = None,
    tool_filter: list[str] | None = None,
    use_mcp_resources: bool = False,
) -> McpToolset:
    headers = {"Authorization": f"Bearer {bearer_token}"} if bearer_token else None
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=url,
            headers=headers,
            timeout=30.0,
        ),
        tool_filter=tool_filter,
        use_mcp_resources=use_mcp_resources,
    )
