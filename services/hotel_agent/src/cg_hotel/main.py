from cg_common.auth import issue_local_token
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_common.web import CurrentPrincipal, bearer_token, create_service_app
from fastapi import APIRouter, Header
from pydantic import BaseModel, Field

from cg_hotel import a2a_server, webhook
from cg_hotel.planner import (
    TripStateOut,
    execute_approved_trip,
    get_or_create_session,
    get_session,
    plan_trip,
    refresh_session_status,
)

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
    if get_settings().auth_provider != "local":
        raise CGError("NOT_FOUND", "Demo sign-in is only available with AUTH_PROVIDER=local")
    subject = body.email.strip().lower()
    token = issue_local_token(
        subject,
        scopes=[
            "railways:read",
            "railways:book",
            "wildlife:read",
            "wildlife:book",
            "immigration:eta.submit",
        ],
        lifetime_seconds=3600,
        email=subject,
        name=body.name,
        azp=get_settings().wso2_cinnamon_client_id,
        email_verified=True,
    )
    return DemoLoginOut(access_token=token, subject=subject, name=body.name)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None


@api_router.post("/chat", response_model=TripStateOut)
async def chat(
    body: ChatIn,
    principal: CurrentPrincipal,
    authorization: str | None = Header(default=None),
) -> TripStateOut:
    session = get_or_create_session(body.session_id, principal.subject)
    if session.user_id != principal.subject:
        raise CGError("FORBIDDEN", "Not your trip session")
    return await plan_trip(session, body.message, bearer_token(authorization))


@api_router.post("/sessions/{session_id}/execute", response_model=TripStateOut)
async def execute_trip(
    session_id: str,
    principal: CurrentPrincipal,
    authorization: str | None = Header(default=None),
) -> TripStateOut:
    session = get_session(session_id)
    if session.user_id != principal.subject:
        raise CGError("FORBIDDEN", "Not your trip session")
    return await execute_approved_trip(session, bearer_token(authorization))


@api_router.get("/sessions/{session_id}/status", response_model=TripStateOut)
async def session_status(
    session_id: str,
    principal: CurrentPrincipal,
    authorization: str | None = Header(default=None),
) -> TripStateOut:
    session = get_session(session_id)
    if session.user_id != principal.subject:
        raise CGError("FORBIDDEN", "Not your trip session")
    return await refresh_session_status(session, bearer_token(authorization))


app = create_service_app(
    "hotel-agent", accepted_apps=lambda settings: (settings.wso2_cinnamon_client_id,)
)
app.include_router(api_router)
app.include_router(webhook.router)
app.include_router(a2a_server.router)
