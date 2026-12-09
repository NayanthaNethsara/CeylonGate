import json
from typing import Any

from cg_common.cache import get_cache
from cg_common.web import client_ip_for, enforce_rate_limit
from fastapi import APIRouter, Request

from cg_portal.db import Session
from cg_portal.impact import compute_impact

router = APIRouter(tags=["public"])

PUBLIC_IMPACT_CACHE_KEY = "cg:public_impact:v1"
PUBLIC_IMPACT_CACHE_TTL_SECONDS = 60


@router.get("/impact")
async def public_impact(request: Request, session: Session) -> dict[str, Any]:
    """Public aggregate impact figures for judges and transparency; counts under 5 are hidden."""
    await enforce_rate_limit(f"public_impact:{client_ip_for(request)}", 60, 60)
    redis = get_cache().client()
    cached = await redis.get(PUBLIC_IMPACT_CACHE_KEY)
    if cached:
        return dict(json.loads(cached))
    report = await compute_impact(session)
    await redis.set(
        PUBLIC_IMPACT_CACHE_KEY,
        json.dumps(report, default=str),
        ex=PUBLIC_IMPACT_CACHE_TTL_SECONDS,
    )
    return report
