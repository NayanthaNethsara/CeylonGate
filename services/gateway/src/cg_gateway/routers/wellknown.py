from typing import Any

from cg_common.signing import public_jwks
from fastapi import APIRouter

router = APIRouter(prefix="/.well-known", tags=["well-known"])


@router.get("/jwks.json")
async def jwks() -> dict[str, Any]:
    return public_jwks()
