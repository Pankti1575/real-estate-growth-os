"""App factory. Run locally with:  uvicorn app.main:app --reload"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.core.ratelimit import RateLimitMiddleware
from app.modules.health.router import router as health_router

VERSION = "0.2.0"  # semantic versioning (SRS REL-001)


def create_app() -> FastAPI:
    configure_logging()
    show_docs = settings.environment != "production"

    app = FastAPI(
        title=settings.app_name,
        version=VERSION,
        docs_url="/docs" if show_docs else None,
        redoc_url=None,
        openapi_url=f"{settings.api_v1_prefix}/openapi.json" if show_docs else None,
    )

    # Middleware added LAST runs FIRST. Order on the way in:
    # request context (id, IP, log line) -> CORS (so even a 429 carries CORS headers) -> rate limit
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,  # the refresh-token cookie
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-CSRF-Token"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
