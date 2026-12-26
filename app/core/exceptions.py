"""Domain exceptions and consistent API error envelope."""

from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base application exception mapped to a structured JSON error response."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []


class AuthenticationError(AppError):
    def __init__(self, message: str = "Authentication required or token invalid.") -> None:
        super().__init__(status_code=401, code="UNAUTHENTICATED", message=message)


class AuthorizationError(AppError):
    def __init__(self, message: str = "You do not have permission to perform this action.") -> None:
        super().__init__(status_code=403, code="FORBIDDEN", message=message)


class NotFoundError(AppError):
    def __init__(self, message: str = "Requested resource was not found.") -> None:
        super().__init__(status_code=404, code="NOT_FOUND", message=message)


class ConflictError(AppError):
    def __init__(self, message: str = "Operation conflicts with current resource state.") -> None:
        super().__init__(status_code=409, code="CONFLICT", message=message)


class ValidationFailedError(AppError):
    def __init__(
        self,
        message: str = "Action or payload failed validation.",
        code: str = "INVALID_ACTION",
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(status_code=422, code=code, message=message, details=details)


class BadRequestError(AppError):
    def __init__(self, message: str = "Invalid request.") -> None:
        super().__init__(status_code=400, code="BAD_REQUEST", message=message)


class RateLimitError(AppError):
    def __init__(self, message: str = "Rate limit exceeded. Please retry later.") -> None:
        super().__init__(status_code=429, code="RATE_LIMITED", message=message)


class IntegrationNotConfiguredError(AppError):
    def __init__(self, integration: str) -> None:
        super().__init__(
            status_code=503,
            code="INTEGRATION_NOT_CONFIGURED",
            message=f"Required integration '{integration}' is not configured.",
        )


class ExternalServiceError(AppError):
    def __init__(self, service: str, message: str = "Upstream service unavailable.") -> None:
        super().__init__(
            status_code=502,
            code="UPSTREAM_ERROR",
            message=f"{service}: {message}",
        )


def _request_id_from(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


def build_error_payload(
    *,
    code: str,
    message: str,
    request_id: str,
    details: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "request_id": request_id,
            "details": details or [],
        }
    }


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=build_error_payload(
            code=exc.code,
            message=exc.message,
            request_id=_request_id_from(request),
            details=exc.details,
        ),
    )


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = [
        {"loc": [str(part) for part in err.get("loc", [])], "msg": err.get("msg", "")}
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content=build_error_payload(
            code="VALIDATION_ERROR",
            message="Request payload failed schema validation.",
            request_id=_request_id_from(request),
            details=details,
        ),
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    # Never expose internal stack traces in API responses
    return JSONResponse(
        status_code=500,
        content=build_error_payload(
            code="INTERNAL_ERROR",
            message="An unexpected internal error occurred.",
            request_id=_request_id_from(request),
            details=[],
        ),
    )
