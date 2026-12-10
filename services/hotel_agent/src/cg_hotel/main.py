import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, FastAPI, Path, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from cg_hotel import a2a_server, fleet, planner, rooms, watcher, webhook
from cg_hotel.auth import (
    CurrentGuest,
    Guest,
    issue_session,
    passcode_matches,
    passcode_required,
)
from cg_hotel.concierge_flow import run_turn
from cg_hotel.config import get_settings
from cg_hotel.errors import HotelError, install_error_handlers
from cg_hotel.planner import TripSession, TripStateOut, TripSummaryOut
from cg_hotel.security import (
    GuardMiddleware,
    check_login_lockout,
    client_address,
    enforce_guest,
    record_login_failure,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

api_router = APIRouter(prefix="/api/concierge", tags=["concierge"])
fleet_router = APIRouter(prefix="/api/fleet", tags=["fleet"])

SessionId = Annotated[str, Path(pattern=r"^ses_[0-9a-f]{16}$")]
RideId = Annotated[str, Path(pattern=r"^ride_[0-9a-f]{12}$")]
Reference = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{3,40}$")]


class DemoLoginIn(BaseModel):
    passcode: str = Field(default="", max_length=128)


class DemoLoginOut(BaseModel):
    access_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int
    subject: str
    name: str


class DemoGuestOut(BaseModel):
    name: str
    email: str
    passcode_required: bool


@api_router.get("/demo-login", response_model=DemoGuestOut)
async def demo_guest() -> DemoGuestOut:
    """Who the demo sign-in signs in as, so the login page can show it."""
    settings = get_settings()
    return DemoGuestOut(
        name=settings.demo_guest_name,
        email=settings.demo_guest_email,
        passcode_required=passcode_required(settings),
    )


@api_router.post("/demo-login", response_model=DemoLoginOut)
async def demo_login(body: DemoLoginIn, request: Request) -> DemoLoginOut:
    settings = get_settings()
    address = client_address(request)
    check_login_lockout(address)
    if not passcode_matches(settings, body.passcode):
        record_login_failure(address)
        logger.warning("demo sign-in refused: wrong passcode")
        raise HotelError("UNAUTHENTICATED", "That passcode is not right")
    token, lifetime = issue_session(settings)
    return DemoLoginOut(
        access_token=token,
        expires_in=lifetime,
        subject=settings.demo_guest_email.strip().lower(),
        name=settings.demo_guest_name,
    )


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    session_id: str | None = Field(default=None, pattern=r"^ses_[0-9a-f]{16}$")


def _own(session: TripSession, guest: Guest) -> TripSession:
    if session.user_id != guest.subject:
        # The same answer as a missing trip, so ids cannot be probed.
        raise HotelError("NOT_FOUND", "Trip session not found")
    return session


@api_router.post("/chat", response_model=TripStateOut)
async def chat(body: ChatIn, guest: CurrentGuest) -> TripStateOut:
    enforce_guest("chat", guest.subject)
    session = planner.get_or_create_session(body.session_id, guest.subject)
    return await run_turn(_own(session, guest), body.message.strip())


@api_router.get("/sessions", response_model=list[TripSummaryOut])
async def my_trips(guest: CurrentGuest) -> list[TripSummaryOut]:
    enforce_guest("read", guest.subject)
    return planner.list_sessions(guest.subject)


@api_router.get("/sessions/{session_id}", response_model=TripStateOut)
async def read_trip(session_id: SessionId, guest: CurrentGuest) -> TripStateOut:
    """The trip as it stands, with any updates the agents posted since. Cheap: no gateway
    calls, so the app can poll it while the guest has the page open."""
    enforce_guest("read", guest.subject)
    return planner.view_session(_own(planner.get_session(session_id), guest))


@api_router.post("/sessions/{session_id}/hold", response_model=TripStateOut)
async def hold_trip(session_id: SessionId, guest: CurrentGuest) -> TripStateOut:
    enforce_guest("book", guest.subject)
    session = _own(planner.get_session(session_id), guest)
    return planner.say(session, await planner.hold_trip(session), session.suggestions)


@api_router.post("/sessions/{session_id}/execute", response_model=TripStateOut)
async def execute_trip(session_id: SessionId, guest: CurrentGuest) -> TripStateOut:
    enforce_guest("book", guest.subject)
    session = _own(planner.get_session(session_id), guest)
    text = await planner.begin_booking(session)
    return planner.say(session, text, session.suggestions)


@api_router.post("/sessions/{session_id}/bookings/{reference}/refund", response_model=TripStateOut)
async def refund_booking(
    session_id: SessionId, reference: Reference, guest: CurrentGuest
) -> TripStateOut:
    enforce_guest("refund", guest.subject)
    return await planner.request_closure_refund(
        _own(planner.get_session(session_id), guest), reference
    )


@api_router.get("/sessions/{session_id}/status", response_model=TripStateOut)
async def session_status(session_id: SessionId, guest: CurrentGuest) -> TripStateOut:
    enforce_guest("agent", guest.subject)
    return await planner.refresh_session_status(_own(planner.get_session(session_id), guest))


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
    enforce_guest("read", guest.subject)
    return fleet.list_rides(guest.subject)


@fleet_router.post("/rides", response_model=fleet.RideOut)
async def create_fleet_ride(body: RideRequestIn, guest: CurrentGuest) -> fleet.RideOut:
    enforce_guest("ride", guest.subject)
    return await fleet.request_ride(body.message, guest.subject)


@fleet_router.get("/rides/{ride_id}", response_model=fleet.RideOut)
async def read_fleet_ride(ride_id: RideId, guest: CurrentGuest) -> fleet.RideOut:
    enforce_guest("read", guest.subject)
    return fleet.to_out(fleet.get_ride(ride_id, guest.subject))


@fleet_router.post("/rides/{ride_id}/refresh", response_model=fleet.RideOut)
async def refresh_fleet_ride(ride_id: RideId, guest: CurrentGuest) -> fleet.RideOut:
    enforce_guest("agent", guest.subject)
    return await fleet.refresh(fleet.get_ride(ride_id, guest.subject), "Live check")


@fleet_router.get("/feed", response_model=list[GovernmentEventOut])
async def government_feed(guest: CurrentGuest) -> list[GovernmentEventOut]:
    enforce_guest("read", guest.subject)
    return [GovernmentEventOut(**event) for event in watcher.state.recent]


async def _every(seconds: float, name: str, work: Callable[[], Awaitable[Any]]) -> None:
    """Run one background agent round after another; a failed round never stops the loop."""
    while True:
        try:
            await work()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("%s round failed", name)
        await asyncio.sleep(seconds)


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    rooms.load_rooms()
    fleet.load_rides()
    planner.load_sessions()
    tasks = []
    if settings.watch_events:
        tasks.append(asyncio.create_task(watcher.watch_government_events()))
    if settings.background_agents:
        tasks.append(
            asyncio.create_task(
                _every(
                    settings.dispatch_interval_seconds, "fleet agent", planner.run_fleet_agent_once
                )
            )
        )
        tasks.append(
            asyncio.create_task(
                _every(
                    settings.task_poll_seconds, "task watcher", planner.watch_government_tasks_once
                )
            )
        )
        tasks.append(
            asyncio.create_task(
                _every(
                    settings.consent_poll_seconds, "consent watcher", planner.watch_consents_once
                )
            )
        )
    yield
    for task in tasks:
        task.cancel()
    for task in tasks:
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
app.add_middleware(GuardMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in _hotel_settings.cors_origins.split(",") if o.strip()],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
    max_age=600,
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
