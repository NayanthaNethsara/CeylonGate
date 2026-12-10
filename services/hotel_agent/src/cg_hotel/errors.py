from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

STATUS_BY_CODE = {
    "UNAUTHENTICATED": 401,
    "FORBIDDEN": 403,
    "CONSENT_REQUIRED": 403,
    "PARTNER_REVOKED": 403,
    "NOT_FOUND": 404,
    "NO_PARTNER_AVAILABILITY": 409,
    "CONFLICT": 409,
    "VALIDATION_ERROR": 422,
    "RATE_LIMITED": 429,
    "UPSTREAM_ERROR": 502,
    "UNAVAILABLE": 503,
}


class HotelError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    @property
    def status_code(self) -> int:
        return STATUS_BY_CODE.get(self.code, 400)


def _body(code: str, message: str) -> dict[str, dict[str, str | None]]:
    return {"error": {"code": code, "message": message, "trace_id": None}}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HotelError)
    async def handle_hotel_error(_request: Request, exc: HotelError) -> JSONResponse:
        headers = {"Retry-After": "30"} if exc.code == "RATE_LIMITED" else None
        return JSONResponse(
            status_code=exc.status_code, content=_body(exc.code, exc.message), headers=headers
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422, content=_body("VALIDATION_ERROR", str(exc.errors()[:3]))
        )
