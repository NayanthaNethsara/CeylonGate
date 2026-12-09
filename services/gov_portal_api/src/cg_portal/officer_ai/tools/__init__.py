from typing import Any

from cg_portal.officer_ai.context import OfficerContext
from cg_portal.officer_ai.tools.drafts import build_draft_tools, draft_view
from cg_portal.officer_ai.tools.railways import build_railways_tools
from cg_portal.officer_ai.tools.wildlife import build_wildlife_tools


def build_lookup_tools(ctx: OfficerContext) -> list[Any]:
    """The read-only tools of the officer's department."""
    if ctx.department == "wildlife":
        return build_wildlife_tools(ctx)
    return build_railways_tools(ctx)


__all__ = ["build_draft_tools", "build_lookup_tools", "draft_view"]
