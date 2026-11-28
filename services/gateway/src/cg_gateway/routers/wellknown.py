from typing import Any

from cg_common.config import get_settings
from cg_common.signing import public_jwks
from fastapi import APIRouter

from cg_gateway.seed import ALL_SCOPES

router = APIRouter(prefix="/.well-known", tags=["well-known"])


@router.get("/jwks.json")
async def jwks() -> dict[str, Any]:
    return public_jwks()


@router.get("/oauth-protected-resource")
async def oauth_protected_resource() -> dict[str, Any]:
    settings = get_settings()
    return {
        "resource": settings.wso2_mcp_resource,
        "authorization_servers": [settings.wso2_base_url] if settings.wso2_base_url else [],
        "scopes_supported": ALL_SCOPES,
        "bearer_methods_supported": ["header"],
    }
