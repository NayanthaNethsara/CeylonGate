import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from cg_ride import gateway_client, watcher
from cg_ride.auth import CurrentPartner, CurrentRider, issue_demo_token
from cg_ride.config import get_settings
from cg_ride.errors import RideError, install_error_handlers
from cg_ride.planner import (
    BookingAttemptOut,
    RideOut,
    get_partner_ride,
    get_ride,
    list_rides,
    refresh,
    request_ride,
    to_out,
    try_booking,
)

logging.basicConfig(level=logging.INFO)

api_router = APIRouter(prefix="/api/rides", tags=["rides"])
partner_router = APIRouter(prefix="/api/partner/rides", tags=["partner rides"])


class DemoLoginIn(BaseModel):
    email: str = "anna@example.de"
    name: str = "Anna Müller"


class DemoLoginOut(BaseModel):
    access_token: str
    subject: str
    name: str


@api_router.post("/demo-login", response_model=DemoLoginOut)
async def demo_login(body: DemoLoginIn) -> DemoLoginOut:
    settings = get_settings()
    if settings.auth_provider != "local":
        raise RideError("NOT_FOUND", "Demo sign-in is only available with RIDE_AUTH_PROVIDER=local")
    subject = body.email.strip().lower()
    token = issue_demo_token(
        subject,
        lifetime_seconds=3600,
        email=subject,
        name=body.name,
        azp=settings.web_client_id,
        email_verified=True,
    )
    return DemoLoginOut(access_token=token, subject=subject, name=body.name)


class RideRequestIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)


class PartnerRideIn(RideRequestIn):
    rider: str | None = Field(default=None, max_length=200)


class GovernmentEventOut(BaseModel):
    id: str | None
    received_at: str
    type: str
    service: str | None
    action: str | None
    target: str | None
    reason: str | None
    rides_updated: list[str]


class AccessOut(BaseModel):
    client_id: str
    scopes: list[str]
    partners: list[str]
    watching_events: bool


@api_router.get("", response_model=list[RideOut])
async def my_rides(rider: CurrentRider) -> list[RideOut]:
    return list_rides(rider.subject)


@api_router.get("/feed", response_model=list[GovernmentEventOut])
async def government_feed(_rider: CurrentRider) -> list[GovernmentEventOut]:
    return [GovernmentEventOut(**event) for event in watcher.state.recent]


@api_router.get("/access", response_model=AccessOut)
async def access(_rider: CurrentRider) -> AccessOut:
    settings = get_settings()
    partners = [
        entry.split(":", 1)[0].strip() for entry in settings.partner_keys.split(",") if ":" in entry
    ]
    return AccessOut(
        client_id=settings.client_id,
        scopes=gateway_client.AGENT_SCOPES.split(),
        partners=partners,
        watching_events=watcher.state.connected,
    )


@api_router.post("", response_model=RideOut)
async def create_ride(body: RideRequestIn, rider: CurrentRider) -> RideOut:
    return await request_ride(body.message, rider.subject)


@api_router.get("/{ride_id}", response_model=RideOut)
async def read_ride(ride_id: str, rider: CurrentRider) -> RideOut:
    return to_out(get_ride(ride_id, rider.subject))


@api_router.post("/{ride_id}/refresh", response_model=RideOut)
async def refresh_ride(ride_id: str, rider: CurrentRider) -> RideOut:
    return await refresh(get_ride(ride_id, rider.subject), "Live check")


@api_router.post("/{ride_id}/try-booking", response_model=BookingAttemptOut)
async def try_booking_for_rider(ride_id: str, rider: CurrentRider) -> BookingAttemptOut:
    return await try_booking(get_ride(ride_id, rider.subject))


@partner_router.post("", response_model=RideOut)
async def create_partner_ride(body: PartnerRideIn, partner: CurrentPartner) -> RideOut:
    rider = (body.rider or f"partner:{partner}").strip().lower()
    return await request_ride(body.message, rider, partner)


@partner_router.get("/{ride_id}", response_model=RideOut)
async def read_partner_ride(ride_id: str, partner: CurrentPartner) -> RideOut:
    return to_out(get_partner_ride(ride_id, partner))


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    task = (
        asyncio.create_task(watcher.watch_government_events())
        if get_settings().watch_events
        else None
    )
    yield
    if task:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="ride-agent", lifespan=lifespan)
install_error_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in get_settings().cors_origins.split(",") if origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
async def healthz() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "ride-agent",
        "watching_events": watcher.state.connected,
    }


@app.get("/.well-known/agent-card.json")
async def agent_card() -> dict[str, Any]:
    base = get_settings().public_url.rstrip("/")
    return {
        "name": "Uber Sri Lanka ride agent (demo)",
        "description": (
            "Schedules station drop-offs and safari transfers from live CeylonGate train and "
            "park status, and moves pickups when the government announces a change."
        ),
        "version": "1.0.0",
        "url": f"{base}/api/rides",
        "capabilities": {"streaming": False, "pushNotifications": False},
        "skills": [
            {
                "id": "station_dropoff",
                "name": "Station drop-off",
                "description": "Pickup timed to a train's live departure, delay and platform.",
                "tags": ["mobility", "railways"],
            },
            {
                "id": "partner_transfer",
                "name": "Transfer for a partner's guest",
                "description": (
                    "Hotels book a station transfer for their guest at /api/partner/rides "
                    "with an X-Partner-Key."
                ),
                "tags": ["mobility", "partners"],
            },
            {
                "id": "safari_transfer",
                "name": "Safari transfer",
                "description": "Pickup timed to a park gate, avoiding closed blocks.",
                "tags": ["mobility", "wildlife"],
            },
        ],
    }


app.include_router(api_router)
app.include_router(partner_router)
