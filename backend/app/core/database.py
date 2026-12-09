"""Database engine, session factory and the declarative Base every model inherits from.

Contract:
- Routers get a session with `db: DbSession` (see deps.py) and pass it to services.
- Services own the transaction: they call `db.commit()` once at the end of a write.
- Background jobs use `session_scope()` because they run outside a request.

Row-level security (SRS FR-011, ARCH-001): every transaction starts by telling PostgreSQL
which tenant it works for (`app.tenant_id`). Policies on tenant tables then hide every other
tenant's rows, even if a query forgets its `WHERE tenant_id = ...`. The tenant comes from
`session.info`, set by `set_tenant_context()` (normal requests) or `bypass_rls()` (system work:
login, Super Admin platform actions, cross-tenant jobs, seed scripts).
"""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import MetaData, create_engine, event, text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import DeclarativeBase, Session, SessionTransaction, sessionmaker

from app.core.config import settings

# Predictable constraint names make Alembic migrations stable and readable.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

_SET_CONTEXT_SQL = text(
    "SELECT set_config('app.tenant_id', :tenant_id, true), "
    "set_config('app.bypass_rls', :bypass, true)"
)


def _apply_context(session: Session, connection: Connection) -> None:
    tenant_id = session.info.get("tenant_id")
    connection.execute(
        _SET_CONTEXT_SQL,
        {
            "tenant_id": str(tenant_id) if tenant_id else "",
            "bypass": "on" if session.info.get("bypass_rls") else "off",
        },
    )


@event.listens_for(Session, "after_begin")
def _on_transaction_begin(
    session: Session, transaction: SessionTransaction, connection: Connection
) -> None:
    # `true` = transaction-local: the setting disappears at COMMIT/ROLLBACK, so a pooled
    # connection can never carry one tenant's context into another request.
    _apply_context(session, connection)


def set_tenant_context(session: Session, tenant_id: uuid.UUID | None) -> None:
    """Scope this session's queries to one tenant (database level)."""
    session.info["tenant_id"] = tenant_id
    session.info["bypass_rls"] = False
    if session.in_transaction():
        _apply_context(session, session.connection())


def bypass_rls(session: Session) -> None:
    """System work that must see every tenant. Use only in auth, platform and job code."""
    session.info["tenant_id"] = None
    session.info["bypass_rls"] = True
    if session.in_transaction():
        _apply_context(session, session.connection())


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed afterwards."""
    with SessionLocal() as session:
        yield session


@contextmanager
def session_scope(*, tenant_id: uuid.UUID | None = None, system: bool = False) -> Iterator[Session]:
    """For Celery tasks and scripts: commit on success, roll back on error.

    Pass `tenant_id` to work inside one builder's data, or `system=True` for jobs that must
    read across tenants (keep those to reads and aggregate counts where you can).
    """
    session = SessionLocal()
    if system:
        bypass_rls(session)
    else:
        set_tenant_context(session, tenant_id)
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
