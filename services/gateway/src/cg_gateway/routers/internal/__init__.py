from cg_common.web import internal_only
from fastapi import APIRouter

from cg_gateway.routers.internal import (
    a2a,
    audit,
    cases,
    citizen,
    ops,
    partners,
    railways,
    wildlife,
)

router = APIRouter(prefix="/internal", tags=["internal"])
for subrouter in (
    partners.router,
    ops.router,
    railways.router,
    wildlife.router,
    citizen.router,
    audit.router,
    a2a.router,
):
    router.include_router(subrouter, dependencies=[internal_only("portal")])
router.include_router(wildlife.reads, dependencies=[internal_only("portal", "sovereign")])
for subrouter in (a2a.updates_router, cases.router):
    router.include_router(subrouter, dependencies=[internal_only("sovereign")])
