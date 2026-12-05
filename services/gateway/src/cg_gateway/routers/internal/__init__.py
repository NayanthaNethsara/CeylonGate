from cg_common.web import InternalOnly
from fastapi import APIRouter

from cg_gateway.routers.internal import a2a, audit, citizen, ops, partners

router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[InternalOnly])
for subrouter in (partners.router, ops.router, citizen.router, audit.router, a2a.router):
    router.include_router(subrouter)
