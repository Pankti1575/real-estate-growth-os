"""Alembic environment: points migrations at our models and the database OWNER connection.

Two database roles (SRS ARCH-001, FR-011):
- MIGRATION_DATABASE_URL: the owner. Creates tables, policies and grants. Only Alembic uses it.
- DATABASE_URL: the app role (APP_DB_ROLE). Can read and write rows, cannot change the schema,
  and is subject to row-level security.
After every upgrade this file grants the app role access to all tables, so new tables never
need a hand-written GRANT.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection, engine_from_config, pool, text

import app.models  # noqa: F401  - registers every model on Base.metadata
from app.core.config import settings
from app.core.database import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Tests pass their own URL via `config.attributes["database_url"]`.
database_url = config.attributes.get("database_url") or settings.migrations_url
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

target_metadata = Base.metadata


def _grant_app_role(connection: Connection) -> None:
    role = config.attributes.get("app_db_role", settings.app_db_role)
    if not role:
        return
    exists = connection.execute(
        text("SELECT 1 FROM pg_roles WHERE rolname = :role"), {"role": role}
    ).scalar()
    if not exists:
        print(f"WARNING: app role '{role}' does not exist; skipped GRANTs")  # noqa: T201
        return
    quoted = connection.dialect.identifier_preparer.quote(role)
    connection.execute(text(f"GRANT USAGE ON SCHEMA public TO {quoted}"))
    connection.execute(
        text(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {quoted}")
    )
    connection.execute(text(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {quoted}"))
    connection.execute(text(f"REVOKE ALL ON alembic_version FROM {quoted}"))


def run_migrations_offline() -> None:
    """Emit SQL to stdout instead of running it: `alembic upgrade head --sql`."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
            _grant_app_role(connection)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
