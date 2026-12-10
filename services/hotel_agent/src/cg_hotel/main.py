import asyncio
import contextlib
import logging
import time
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from cg_hotel import a2a_server, fleet, watcher, webhook
from cg_hotel.auth import CurrentGuest, Guest, issue_demo_token
from cg_hotel.config import get_settings
from cg_hotel.errors import HotelError, install_error_handlers
from cg_hotel.planner import (
    TripSession,
    TripStateOut,
    execute_approved_trip,
    get_or_create_session,
    get_session,
    plan_trip,
    refresh_session_status,
    request_closure_refund,
)

logging.basicConfig(level=logging.INFO)

api_router = APIRouter(prefix="/api/concierge", tags=["concierge"])
fleet_router = APIRouter(prefix="/api/fleet", tags=["fleet"])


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
        raise HotelError(
            "NOT_FOUND", "Demo sign-in is only available with HOTEL_AUTH_PROVIDER=local"
        )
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


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None


_rate_buckets: dict[str, tuple[float, float]] = {}


def _enforce_guest_rate_limit(key: str, capacity: int, per_seconds: float) -> None:
    now = time.monotonic()
    refill_per_sec = capacity / per_seconds
    tokens, last_ts = _rate_buckets.get(key, (float(capacity), now))
    tokens = min(float(capacity), tokens + (now - last_ts) * refill_per_sec)
    if tokens < 1.0:
        _rate_buckets[key] = (tokens, now)
        raise HotelError("RATE_LIMITED", "Too many requests; slow down")
    _rate_buckets[key] = (tokens - 1.0, now)


def _own(session: TripSession, guest: Guest) -> TripSession:
    if session.user_id != guest.subject:
        raise HotelError("FORBIDDEN", "Not your trip session")
    return session


@api_router.post("/chat", response_model=TripStateOut)
async def chat(body: ChatIn, guest: CurrentGuest) -> TripStateOut:
    _enforce_guest_rate_limit(f"chat:{guest.subject}", 30, 60)
    session = _own(get_or_create_session(body.session_id, guest.subject), guest)
    return await plan_trip(session, body.message, guest.token)


@api_router.post("/sessions/{session_id}/execute", response_model=TripStateOut)
async def execute_trip(session_id: str, guest: CurrentGuest) -> TripStateOut:
    _enforce_guest_rate_limit(f"execute:{guest.subject}", 10, 60)
    return await execute_approved_trip(_own(get_session(session_id), guest), guest.token)


@api_router.post("/sessions/{session_id}/bookings/{reference}/refund", response_model=TripStateOut)
async def refund_booking(session_id: str, reference: str, guest: CurrentGuest) -> TripStateOut:
    _enforce_guest_rate_limit(f"refund:{guest.subject}", 10, 60)
    return await request_closure_refund(_own(get_session(session_id), guest), reference)


@api_router.get("/sessions/{session_id}/status", response_model=TripStateOut)
async def session_status(session_id: str, guest: CurrentGuest) -> TripStateOut:
    return await refresh_session_status(_own(get_session(session_id), guest), guest.token)


class RideRequestIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)


class GovernmentEventOut(BaseModel):
    id: str | None
    received_at: str
    type: str
    service: str | None
    action: str | None
    target: str | None
    reason: str | None
    rides_updated: list[str]


@fleet_router.get("/rides", response_model=list[fleet.RideOut])
async def list_fleet_rides(guest: CurrentGuest) -> list[fleet.RideOut]:
    return fleet.list_rides(guest.subject)


@fleet_router.post("/rides", response_model=fleet.RideOut)
async def create_fleet_ride(body: RideRequestIn, guest: CurrentGuest) -> fleet.RideOut:
    return await fleet.request_ride(body.message, guest.subject)


@fleet_router.get("/rides/{ride_id}", response_model=fleet.RideOut)
async def read_fleet_ride(ride_id: str, guest: CurrentGuest) -> fleet.RideOut:
    return fleet.to_out(fleet.get_ride(ride_id, guest.subject))


@fleet_router.post("/rides/{ride_id}/refresh", response_model=fleet.RideOut)
async def refresh_fleet_ride(ride_id: str, guest: CurrentGuest) -> fleet.RideOut:
    return await fleet.refresh(fleet.get_ride(ride_id, guest.subject), "Live check")


@fleet_router.get("/feed", response_model=list[GovernmentEventOut])
async def government_feed(_guest: CurrentGuest) -> list[GovernmentEventOut]:
    return [GovernmentEventOut(**event) for event in watcher.state.recent]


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


_hotel_settings = get_settings()
_is_prod = _hotel_settings.app_env == "production"
app = FastAPI(
    title="hotel-agent",
    lifespan=lifespan,
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
    openapi_url=None if _is_prod else "/openapi.json",
)
install_error_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in _hotel_settings.cors_origins.split(",") if origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
async def healthz() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "hotel-agent",
        "watching_events": watcher.state.connected,
    }


app.include_router(api_router)
app.include_router(fleet_router)
app.include_router(webhook.router)
app.include_router(a2a_server.router)
