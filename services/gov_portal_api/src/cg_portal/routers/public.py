from typing import Any

from cg_common.web import client_ip_for, enforce_rate_limit
from fastapi import APIRouter, Request

from cg_portal.db import Session
from cg_portal.impact import compute_impact

router = APIRouter(tags=["public"])


@router.get("/impact")
async def public_impact(request: Request, session: Session) -> dict[str, Any]:
    """Public aggregate impact figures for judges and transparency; counts under 5 are hidden."""
    await enforce_rate_limit(f"public_impact:{client_ip_for(request)}", 60, 60)
    return await compute_impact(session)
