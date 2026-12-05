import logging

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from cg_hotel import a2a_server, webhook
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
)

logging.basicConfig(level=logging.INFO)

api_router = APIRouter(prefix="/api/concierge", tags=["concierge"])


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


def _own(session: TripSession, guest: Guest) -> TripSession:
    if session.user_id != guest.subject:
        raise HotelError("FORBIDDEN", "Not your trip session")
    return session


@api_router.post("/chat", response_model=TripStateOut)
async def chat(body: ChatIn, guest: CurrentGuest) -> TripStateOut:
    session = _own(get_or_create_session(body.session_id, guest.subject), guest)
    return await plan_trip(session, body.message, guest.token)


@api_router.post("/sessions/{session_id}/execute", response_model=TripStateOut)
async def execute_trip(session_id: str, guest: CurrentGuest) -> TripStateOut:
    return await execute_approved_trip(_own(get_session(session_id), guest), guest.token)


@api_router.get("/sessions/{session_id}/status", response_model=TripStateOut)
async def session_status(session_id: str, guest: CurrentGuest) -> TripStateOut:
    return await refresh_session_status(_own(get_session(session_id), guest), guest.token)


app = FastAPI(title="hotel-agent")
install_error_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in get_settings().cors_origins.split(",") if origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "hotel-agent"}


app.include_router(api_router)
app.include_router(webhook.router)
app.include_router(a2a_server.router)
