"""Cross-cutting security controls from SRS section 8 (no single module owns these)."""

import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import mask_sensitive
from tests.factories import auth_headers, make_tenant, make_user


@pytest.fixture
def low_rate_limit(monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr(settings, "rate_limit_per_minute", 3)
    return 3


def test_rate_limit_answers_429_with_retry_after(client: TestClient, low_rate_limit: int) -> None:
    answers = [client.get("/api/v1/auth/me").status_code for _ in range(low_rate_limit + 1)]

    assert answers == [401, 401, 401, 429]  # API-SEC-006: 100/min in production
    blocked = client.get("/api/v1/auth/me")
    assert blocked.json()["code"] == "rate_limited"
    assert 1 <= int(blocked.headers["Retry-After"]) <= 60


def test_rate_limit_counts_each_user_separately(
    client: TestClient, db: Session, low_rate_limit: int
) -> None:
    tenant = make_tenant(db)
    busy, other = make_user(db, tenant), make_user(db, tenant)
    busy_headers, other_headers = auth_headers(db, busy), auth_headers(db, other)

    for _ in range(low_rate_limit):
        client.get("/api/v1/auth/me", headers=busy_headers)

    assert client.get("/api/v1/auth/me", headers=busy_headers).status_code == 429
    assert client.get("/api/v1/auth/me", headers=other_headers).status_code == 200


def test_health_checks_are_not_rate_limited(client: TestClient, low_rate_limit: int) -> None:
    answers = {client.get("/health").status_code for _ in range(low_rate_limit + 2)}
    assert answers == {200}


@pytest.mark.parametrize(
    ("raw", "masked"),
    [
        ("login failed for priya.shah@example.com", "login failed for p***@example.com"),
        ("call +91 9876543210 now", "call ******3210 now"),
        ("lead phone 9876543210", "lead phone ******3210"),
        ("order 2026120812345 total", "order 2026120812345 total"),  # not a mobile number
    ],
)
def test_logs_mask_emails_and_phone_numbers(raw: str, masked: str) -> None:
    assert mask_sensitive(raw) == masked


def test_masking_applies_to_real_log_lines(caplog: pytest.LogCaptureFixture) -> None:
    from app.core.logging import _ContextFilter

    logger = logging.getLogger("tests.masking")
    logger.addFilter(_ContextFilter())
    with caplog.at_level(logging.INFO, logger="tests.masking"):
        logger.info("new lead %s / %s", "amit@example.com", "9123456789")

    assert caplog.messages == ["new lead a***@example.com / ******6789"]


def test_unexpected_errors_do_not_leak_internals(client: TestClient) -> None:
    from app.main import app

    @app.get("/api/v1/_boom", include_in_schema=False)
    def boom() -> None:
        raise RuntimeError("password=hunter2 in a stack trace")

    try:
        with TestClient(app, raise_server_exceptions=False) as quiet:
            response = quiet.get("/api/v1/_boom")
    finally:
        app.router.routes = [
            r for r in app.router.routes if getattr(r, "path", "") != "/api/v1/_boom"
        ]

    assert response.status_code == 500
    assert response.json() == {"error": "Internal server error", "code": "internal_error"}
    assert response.headers["X-Request-ID"]
