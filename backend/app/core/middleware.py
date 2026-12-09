"""Request-context middleware: request id, caller IP and user agent, security headers, and
one access-log line per request that also records the authorization decision
(SRS ARCH-008, SEC-AUTHZ-008, SEC-APP-010).

It is also the last line of defence for bugs: an unhandled exception is logged with its
request id and answered with a plain 500 (no stack trace, no internals) that still carries
the X-Request-ID header, so a user's report can be matched to the log line.

Written as plain ASGI (not BaseHTTPMiddleware) so it adds almost no overhead.
"""

import logging
import re
import time
import uuid

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings
from app.core.exceptions import error_body
from app.core.request_context import client_ip_var, request_id_var, user_agent_var

logger = logging.getLogger("app.access")
error_logger = logging.getLogger("app.errors")

_SAFE_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")

_SECURITY_HEADERS = [
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "strict-origin-when-cross-origin"),
    ("Cache-Control", "no-store"),  # API answers hold personal data: never cache them
]


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope["headers"])
        incoming = headers.get(b"x-request-id", b"").decode("latin-1")
        request_id = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex
        client = scope.get("client")
        tokens = [
            request_id_var.set(request_id),
            client_ip_var.set(client[0] if client else None),
            user_agent_var.set(headers.get(b"user-agent", b"").decode("latin-1")[:255] or None),
        ]
        started = time.perf_counter()
        status_code = 500
        response_started = False

        async def send_with_headers(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status_code = message["status"]
                response_headers = MutableHeaders(scope=message)
                response_headers.append("X-Request-ID", request_id)
                for name, value in _SECURITY_HEADERS:
                    response_headers.setdefault(name, value)
                if not settings.is_local:
                    response_headers.setdefault(
                        "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
                    )
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        except Exception:
            error_logger.exception("Unhandled error on %s %s", scope["method"], scope["path"])
            if response_started:  # too late to change the answer; let the server close it
                raise
            response = JSONResponse(error_body("Internal server error", "internal_error"), 500)
            await response(scope, receive, send_with_headers)
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000
            state = scope.get("state") or {}
            logger.info(
                "%s %s -> %s (%.1f ms) user=%s tenant=%s granted=%s",
                scope["method"],
                scope["path"],
                status_code,
                elapsed_ms,
                state.get("user_id", "-"),
                state.get("tenant_id", "-"),
                state.get("granted", "-"),
            )
            for var, token in zip(
                (request_id_var, client_ip_var, user_agent_var), tokens, strict=True
            ):
                var.reset(token)
