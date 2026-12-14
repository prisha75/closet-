"""Uniform API errors and exception handlers."""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException


def error_body(
    code: str,
    message: str,
    request: Request,
    details: Any | None = None,
) -> dict[str, Any]:
    """Build one consistent error response body."""
    body: dict[str, Any] = {
        "error": {
            "code": code,
            "message": message,
            "request_id": getattr(request.state, "request_id", ""),
        }
    }
    if details is not None:
        body["error"]["details"] = details
    return body


def register_error_handlers(app: FastAPI) -> None:
    """Register uniform handlers for HTTP, validation and server errors."""

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = "HTTP_ERROR"
        details = None
        if isinstance(exc.detail, dict):
            code = exc.detail.get("code", "HTTP_ERROR")
            details = exc.detail.get("details")
            message = exc.detail.get("message", str(exc.detail))
            return JSONResponse(
                status_code=exc.status_code,
                content=error_body(code, message, request, details),
            )
        if exc.status_code == 404:
            code = "NOT_FOUND"
        elif isinstance(exc.detail, str) and exc.detail.isupper():
            code = exc.detail
        messages = {
            "INVALID_CREDENTIALS": "Email or password is incorrect.",
            "INVALID_REFRESH_TOKEN": "The refresh token is invalid or expired.",
            "EMAIL_TAKEN": "An account with this email already exists.",
            "NOT_FOUND": "The requested resource was not found.",
        }
        message = messages.get(code, str(exc.detail))
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(code, message, request),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        details = exc.errors()
        for detail in details:
            context = detail.get("ctx")
            if isinstance(context, dict):
                detail["ctx"] = {
                    key: str(value) if isinstance(value, ValueError) else value
                    for key, value in context.items()
                }
        return JSONResponse(
            status_code=422,
            content=error_body(
                "VALIDATION_ERROR",
                "Request validation failed.",
                request,
                details,
            ),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error(request: Request, exc: IntegrityError) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content=error_body(
                "CONFLICT",
                "The requested resource conflicts with existing data.",
                request,
            ),
        )

    @app.exception_handler(Exception)
    async def server_error(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content=error_body("INTERNAL_ERROR", "An unexpected error occurred.", request),
        )
