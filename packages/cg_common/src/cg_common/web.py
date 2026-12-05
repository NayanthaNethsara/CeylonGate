import hmac
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from cg_common.auth import Principal, verify_token
from cg_common.config import Settings, get_settings
from cg_common.errors import CGError
from cg_common.telemetry import current_trace_id, setup_telemetry

AcceptedApps = Callable[[Settings], tuple[str, ...]]


def create_service_app(
    service_name: str, accepted_apps: AcceptedApps | None = None, **kwargs: object
) -> FastAPI:
    settings = get_settings()
    if settings.app_env == "production" and (problems := settings.production_problems()):
        raise RuntimeError(f"{service_name} refuses to start: {'; '.join(problems)}")
    app = FastAPI(title=service_name, **kwargs)  # type: ignore[arg-type]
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

    return app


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


def require_internal(
    x_internal_token: Annotated[str | None, Header()] = None,
) -> None:
    expected = get_settings().internal_service_token
    if not x_internal_token or not hmac.compare_digest(x_internal_token, expected):
        raise CGError("UNAUTHENTICATED", "Internal service token required")


CurrentPrincipal = Annotated[Principal, Depends(current_principal)]
InternalOnly = Depends(require_internal)
