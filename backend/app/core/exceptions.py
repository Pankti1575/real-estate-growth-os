"""Domain errors and the handlers that turn them into consistent JSON responses.

Services raise these; they never raise HTTPException (services must not know about HTTP).
Every error response has the shape from SRS section 10.4, plus a machine-readable `code`:

    400 {"error": "Validation failed", "code": "validation_error", "details": [...]}
    404 {"error": "Project not found", "code": "not_found"}
    409 {"error": "Duplicate lead", "code": "conflict", "existing_id": "..."}
    422 {"error": "Invalid status transition", "code": "business_rule_violation"}
    429 {"error": "Rate limit exceeded", "code": "rate_limited", "retry_after": 42}

Status codes: 400 = the request is malformed (schema validation); 422 = the request is well
formed but breaks a business rule.
"""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "bad_request"

    def __init__(self, message: str, *, details: Any = None, **extra: Any) -> None:
        super().__init__(message)
        self.message = message
        self.details = details
        self.extra = extra  # extra top-level keys, e.g. existing_id for duplicates


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


class AuthenticationError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "not_authenticated"


class PermissionDeniedError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "permission_denied"


class AccountLockedError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "account_locked"


class BusinessRuleError(AppError):
    """A valid request that breaks a business rule, e.g. booking an already-sold unit."""

    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    code = "business_rule_violation"


def error_body(message: str, code: str, details: Any = None, **extra: Any) -> dict[str, Any]:
    body: dict[str, Any] = {"error": message, "code": code}
    if details is not None:
        body["details"] = details
    body.update(extra)
    return body


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if isinstance(exc, AuthenticationError) else None
        return JSONResponse(
            status_code=exc.status_code,
            content=jsonable_encoder(error_body(exc.message, exc.code, exc.details, **exc.extra)),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Drop the raw input from each issue: it can contain passwords and personal data.
        issues = [{k: v for k, v in e.items() if k != "input"} for e in exc.errors()]
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=jsonable_encoder(error_body("Validation failed", "validation_error", issues)),
        )

    # Unhandled exceptions are answered by RequestContextMiddleware (app/core/middleware.py):
    # it runs outside FastAPI's handlers, so the 500 still gets the request id and headers.
