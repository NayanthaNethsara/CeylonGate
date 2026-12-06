from fastapi import APIRouter

from cg_portal.routers.citizen import assistant, bookings, privacy, profile, railways, wildlife
from cg_portal.routers.citizen.assistant import internal_router

router = APIRouter(prefix="/citizen", tags=["citizen"])
for subrouter in (
    assistant.router,
    profile.router,
    railways.router,
    wildlife.router,
    bookings.router,
    privacy.router,
):
    router.include_router(subrouter)

__all__ = ["router", "internal_router"]
