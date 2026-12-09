"""Health checks for Docker, nginx and uptime monitors. No auth on purpose."""

import logging

import redis
from fastapi import APIRouter, Response, status
from sqlalchemy import text

from app.core.config import settings
from app.core.deps import DbSession

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health")
def liveness() -> dict[str, str]:
    """The process is up. Used by Docker HEALTHCHECK."""
    return {"status": "ok"}


@router.get("/ready")
def readiness(db: DbSession, response: Response) -> dict[str, str]:
    """The app can reach Postgres and Redis (SRS NFR-OBS-005). Returns 503 if either is down."""
    checks = {"database": "ok", "redis": "ok"}
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Readiness: database check failed")
        checks["database"] = "down"
    try:
        redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1).ping()
    except Exception:
        logger.exception("Readiness: redis check failed")
        checks["redis"] = "down"

    healthy = all(value == "ok" for value in checks.values())
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ok" if healthy else "degraded", **checks}
