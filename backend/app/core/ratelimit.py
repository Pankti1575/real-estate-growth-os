"""Rate limiting: 100 requests a minute per user, API key or IP address (SRS API-SEC-006).

Counts live in Redis in one-minute windows, so every API container shares them. If Redis is
unreachable the request is let through and a warning is logged: an outage of the limiter must
not take the CRM down with it.
"""

import asyncio
import hashlib
import json
import logging
import time
import weakref

import jwt
import redis.asyncio as aioredis
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings
from app.core.security import decode_token

logger = logging.getLogger(__name__)

# One client per event loop: an asyncio Redis connection cannot be shared across loops
# (uvicorn has one loop per worker; the test client starts a new loop per test).
_clients: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, aioredis.Redis] = (
    weakref.WeakKeyDictionary()
)


def _client() -> aioredis.Redis:
    loop = asyncio.get_running_loop()
    client = _clients.get(loop)
    if client is None:
        client = aioredis.Redis.from_url(settings.redis_url, socket_connect_timeout=0.5)
        _clients[loop] = client
    return client


def _identity(scope: Scope) -> str:
    """Who to count: the signed-in user, else the API key, else the IP address."""
    headers = dict(scope["headers"])
    auth = headers.get(b"authorization", b"").decode("latin-1")
    if auth.lower().startswith("bearer "):
        try:  # verified, so nobody can burn another user's allowance with a forged token
            return "user:" + decode_token(auth[7:], "access")["sub"]
        except jwt.PyJWTError:
            pass
    api_key = headers.get(b"x-api-key")
    if api_key:
        return "key:" + hashlib.sha256(api_key).hexdigest()[:24]
    client = scope.get("client")
    return "ip:" + (client[0] if client else "unknown")


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(settings.api_v1_prefix):
            await self.app(scope, receive, send)
            return

        now = time.time()
        window = int(now // 60)
        key = f"ratelimit:{_identity(scope)}:{window}"
        try:
            pipe = _client().pipeline()
            pipe.incr(key)
            pipe.expire(key, 65)
            count, _ = await pipe.execute()
        except Exception:  # noqa: BLE001 - fail open, see module docstring
            logger.warning("Rate limiter unavailable; request allowed")
            await self.app(scope, receive, send)
            return

        if count <= settings.rate_limit_per_minute:
            await self.app(scope, receive, send)
            return

        retry_after = max(1, 60 - int(now % 60))
        body = json.dumps(
            {"error": "Rate limit exceeded", "code": "rate_limited", "retry_after": retry_after}
        ).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 429,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"retry-after", str(retry_after).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
