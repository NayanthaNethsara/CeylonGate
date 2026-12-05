from typing import Literal

ErrorCode = Literal[
    "UNAUTHENTICATED",
    "FORBIDDEN",
    "PARTNER_REVOKED",
    "PARTNER_PENDING",
    "KEY_REVOKED",
    "KEY_EXPIRED",
    "WRONG_ENVIRONMENT",
    "IP_NOT_ALLOWED",
    "SERVICE_PAUSED",
    "SCOPE_MISSING",
    "CONSENT_REQUIRED",
    "CONSENT_INVALID",
    "CONSENT_EXCEEDED",
    "RATE_LIMITED",
    "IDENTITY_LIMIT",
    "NO_PARTNER_AVAILABILITY",
    "NO_AVAILABILITY",
    "BLOCK_CLOSED",
    "RUN_CANCELLED",
    "NOT_FOUND",
    "CONFLICT",
    "VALIDATION_ERROR",
    "UPSTREAM_ERROR",
    "SERVICE_UNAVAILABLE",
    "SELF_APPROVAL",
]

STATUS_BY_CODE: dict[str, int] = {
    "UNAUTHENTICATED": 401,
    "FORBIDDEN": 403,
    "PARTNER_REVOKED": 403,
    "PARTNER_PENDING": 403,
    "KEY_REVOKED": 403,
    "KEY_EXPIRED": 403,
    "WRONG_ENVIRONMENT": 403,
    "IP_NOT_ALLOWED": 403,
    "SERVICE_PAUSED": 503,
    "SCOPE_MISSING": 403,
    "CONSENT_REQUIRED": 403,
    "CONSENT_INVALID": 403,
    "CONSENT_EXCEEDED": 403,
    "RATE_LIMITED": 429,
    "IDENTITY_LIMIT": 409,
    "NO_PARTNER_AVAILABILITY": 409,
    "NO_AVAILABILITY": 409,
    "BLOCK_CLOSED": 409,
    "RUN_CANCELLED": 409,
    "NOT_FOUND": 404,
    "CONFLICT": 409,
    "VALIDATION_ERROR": 422,
    "UPSTREAM_ERROR": 502,
    "SERVICE_UNAVAILABLE": 503,
    "SELF_APPROVAL": 403,
}


class CGError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    @property
    def status_code(self) -> int:
        return STATUS_BY_CODE.get(self.code, 400)

    def to_body(self, trace_id: str | None) -> dict[str, dict[str, str | None]]:
        return {"error": {"code": self.code, "message": self.message, "trace_id": trace_id}}
