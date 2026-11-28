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
    issuer = (
        settings.resolved_wso2_issuer
        if settings.auth_provider == "wso2"
        else f"{settings.public_gateway_url.rstrip('/')}/local/oauth2"
    )
    return {
        "resource": settings.wso2_mcp_resource,
        "resource_name": "CeylonGate government services",
        "authorization_servers": [issuer] if issuer else [],
        "scopes_supported": ALL_SCOPES,
        "bearer_methods_supported": ["header"],
        "resource_documentation": f"{settings.public_gateway_url.rstrip('/')}/docs",
    }
