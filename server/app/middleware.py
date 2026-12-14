"""Request middleware."""

import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Attach a non-secret request ID to every request and response."""

    async def dispatch(self, request: Request, call_next: object) -> object:
        """Set the request ID and pass the request onward."""
        request_id = uuid.uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
