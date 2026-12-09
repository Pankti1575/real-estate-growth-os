"""Test setup: a real PostgreSQL test database, rebuilt from migrations on every run.

Why a real Postgres and not SQLite: we use JSONB, Postgres-specific constraints and
row-level security. Tests must exercise the same database production uses.

Two connections, exactly like production:
- TEST_MIGRATION_DATABASE_URL (owner): drops/rebuilds the schema, runs migrations, truncates.
- TEST_DATABASE_URL (app role): what the app under test uses; row-level security applies.

The env vars below are set BEFORE the app is imported, so the app connects to the test DB.
"""

import os

from dotenv import dotenv_values

_env = dotenv_values(".env")
TEST_DB_URL = (
    os.environ.get("TEST_DATABASE_URL")
    or _env.get("TEST_DATABASE_URL")
    or "postgresql+psycopg://growth_app:growth_app@localhost:5432/growth_os_test"
)
TEST_OWNER_URL = (
    os.environ.get("TEST_MIGRATION_DATABASE_URL")
    or _env.get("TEST_MIGRATION_DATABASE_URL")
    or "postgresql+psycopg://growth:growth@localhost:5432/growth_os_test"
)
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["MIGRATION_DATABASE_URL"] = TEST_OWNER_URL
os.environ["ENVIRONMENT"] = "test"
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-test-only-secret-1234")

from collections.abc import Iterator  # noqa: E402

import psycopg  # noqa: E402
import pytest  # noqa: E402
import redis  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, make_url, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.database import Base, SessionLocal, bypass_rls  # noqa: E402
from app.main import app  # noqa: E402

owner_engine = create_engine(TEST_OWNER_URL)


def _create_database_if_missing(url: str) -> None:
    parsed = make_url(url)
    admin_dsn = parsed.set(drivername="postgresql", database="postgres").render_as_string(
        hide_password=False
    )
    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (parsed.database,)
        ).fetchone()
        if not exists:
            conn.execute(f'CREATE DATABASE "{parsed.database}"')


@pytest.fixture(scope="session", autouse=True)
def _database() -> Iterator[None]:
    """Fresh schema per test run, built by the real migrations (so migrations get tested too)."""
    _create_database_if_missing(TEST_OWNER_URL)
    with owner_engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    cfg = Config("alembic.ini")
    cfg.attributes["database_url"] = TEST_OWNER_URL
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def _clean_state() -> Iterator[None]:
    """Every test starts with empty tables and fresh rate-limit counters."""
    redis_client = redis.Redis.from_url(settings.redis_url)
    for key in redis_client.scan_iter("ratelimit:*"):
        redis_client.delete(key)
    yield
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with owner_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db() -> Iterator[Session]:
    """Session for arranging test data. Sees every tenant (like a seed script)."""
    with SessionLocal() as session:
        bypass_rls(session)
        yield session


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
