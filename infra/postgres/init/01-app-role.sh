#!/bin/sh
# Creates the role the application connects as (SRS SEC-DATA-001, ADR 0002).
#
# Two database roles, on purpose:
#   growth      owner: creates tables, runs migrations. Used only by `alembic`.
#   growth_app  the api / worker / beat processes. Cannot create or drop tables, cannot
#               turn off row-level security (NOBYPASSRLS), so one builder's data stays
#               invisible to another even if a query forgets its tenant filter.
#
# Docker runs this once, when the database volume is first created. For an existing
# volume run `make db-app-role` (safe to repeat). Table permissions are granted by
# migrations/env.py after every `alembic upgrade`.
set -eu

APP_USER="${APP_DB_USER:-growth_app}"
APP_PASSWORD="${APP_DB_PASSWORD:-growth_app}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v app_user="$APP_USER" -v app_password="$APP_PASSWORD" <<'SQL'
SELECT format(
  'CREATE ROLE %I LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS',
  :'app_user', :'app_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'app_user')
\gexec
SELECT format('ALTER ROLE %I PASSWORD %L', :'app_user', :'app_password')
\gexec
SQL

echo "app role '$APP_USER' is ready"
