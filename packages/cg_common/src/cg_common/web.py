from collections.abc import Awaitable, Callable, Mapping
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from cg_common.auth import Principal, verify_token
from cg_common.cache import get_cache
from cg_common.config import Settings, get_settings
from cg_common.errors import CGError
from cg_common.internal import Actor, Caller, caller_for, verify_actor
from cg_common.telemetry import current_trace_id, setup_telemetry

AcceptedApps = Callable[[Settings], tuple[str, ...]]
ReadinessCheck = Callable[[], Awaitable[object]]


def create_service_app(
    service_name: str,
    accepted_apps: AcceptedApps | None = None,
    *,
    ready: Mapping[str, ReadinessCheck] | None = None,
    **kwargs: Any,
) -> FastAPI:
    settings = get_settings()
    problems = settings.production_problems(service_name)
    if settings.app_env == "production" and problems:
        raise RuntimeError(f"{service_name} refuses to start: {'; '.join(problems)}")
    if settings.app_env == "production":
        kwargs.setdefault("docs_url", None)
        kwargs.setdefault("redoc_url", None)
        kwargs.setdefault("openapi_url", None)
    app = FastAPI(title=service_name, **kwargs)
    app.state.accepted_apps = accepted_apps
    setup_telemetry(service_name, app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().resolved_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(CGError)
    async def handle_cg_error(_request: Request, exc: CGError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_body(current_trace_id()))

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
        error = CGError("VALIDATION_ERROR", str(exc.errors()[:3]))
        return JSONResponse(status_code=422, content=error.to_body(current_trace_id()))

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "service": service_name}

    @app.get("/readyz")
    async def readyz() -> JSONResponse:
        """Ready only when every dependency answers: the database, and Redis where used."""
        failed = []
        for name, check in (ready or {}).items():
            try:
                await check()
            except Exception:
                failed.append(name)
        status = "unavailable" if failed else "ready"
        return JSONResponse(
            status_code=503 if failed else 200,
            content={"status": status, "service": service_name, "failed": failed},
        )

    return app


def client_ip_for(request: Request) -> str:
    return request.client.host if request.client and request.client.host else "unknown"


async def enforce_rate_limit(key: str, capacity: int, per_seconds: float) -> None:
    allowed = await get_cache().rate_limit_take(key, capacity, capacity / per_seconds)
    if not allowed:
        raise CGError("RATE_LIMITED", "Too many requests; slow down")


def bearer_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise CGError("UNAUTHENTICATED", "Bearer token required")
    return authorization.split(" ", 1)[1].strip()


async def current_principal(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
    x_cg_id_token: Annotated[str | None, Header()] = None,
) -> Principal:
    principal = await verify_token(bearer_token(authorization), id_token=x_cg_id_token)
    accepted: AcceptedApps | None = getattr(request.app.state, "accepted_apps", None)
    if accepted is not None:
        principal.require_app(*accepted(get_settings()))
    return principal


def internal_only(*allowed: Caller) -> Any:
    """Route dependency: only these government services may call. Returns the caller."""

    def dependency(x_internal_token: Annotated[str | None, Header()] = None) -> Caller:
        caller = caller_for(x_internal_token)
        if caller is None:
            raise CGError("UNAUTHENTICATED", "Internal service token required")
        if caller not in allowed:
            raise CGError("FORBIDDEN", f"The {caller} service may not call this route")
        return caller

    return Depends(dependency)


async def acting_actor(x_acting_identity: Annotated[str | None, Header()] = None) -> Actor:
    if not x_acting_identity:
        raise CGError("UNAUTHENTICATED", "Acting identity required")
    return verify_actor(x_acting_identity)


async def acting_officer(actor: Annotated[Actor, Depends(acting_actor)]) -> Actor:
    if actor.kind != "officer":
        raise CGError("FORBIDDEN", "Only an officer may do this")
    return actor


async def acting_citizen(actor: Annotated[Actor, Depends(acting_actor)]) -> Actor:
    if actor.kind != "citizen":
        raise CGError("FORBIDDEN", "Only the citizen may do this")
    return actor


CurrentPrincipal = Annotated[Principal, Depends(current_principal)]
ActingActor = Annotated[Actor, Depends(acting_actor)]
ActingOfficer = Annotated[Actor, Depends(acting_officer)]
ActingCitizen = Annotated[Actor, Depends(acting_citizen)]


def require_officer_department(officer: Actor, department: str) -> None:
    """An officer acts only for their own department, whatever the caller let through."""
    if officer.department != department:
        raise CGError("FORBIDDEN", f"Only {department} officers may do this")


async def railways_officer(officer: ActingOfficer) -> Actor:
    require_officer_department(officer, "railways")
    return officer


RailwaysOfficer = Annotated[Actor, Depends(railways_officer)]
