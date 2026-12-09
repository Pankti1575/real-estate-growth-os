# ADR 0002: Shared database with a tenant_id on every builder-owned row

Status: accepted · December 2026 (row-level security implemented in the boilerplate)

## Decision

All builders share one database and one schema. Every table holding a builder's data has a
non-null `tenant_id` (via `TenantMixin`). Isolation is enforced in four layers (SRS FR-011,
SEC-DATA-001):

1. **Code:** services read tenant-owned rows only through `scoped()` / `get_scoped()`
   (`app/core/tenancy.py`). A row from another tenant answers 404, never 403.
2. **Database:** PostgreSQL row-level security (RLS) on every tenant table. The policy
   `tenant_isolation` allows a row only when `tenant_id = current_setting('app.tenant_id')`.
   `get_current_user` sets that value for the request's transaction (`set_tenant_context`) from
   the signed-in user's token, before the first query. If nothing sets it, a query sees **no
   rows**: the database fails closed.
3. **Database roles:** the app connects as `growth_app` (`NOSUPERUSER NOBYPASSRLS`, no DDL).
   Only migrations connect as the owner `growth`. Superusers and table owners skip RLS, which
   is why the app must never use the owner role. `FORCE ROW LEVEL SECURITY` is set too.
4. **Tests:** `tests/test_tenant_isolation.py` attacks every tenant endpoint from a second
   tenant with full permissions, runs raw SQL with another tenant's context, and fails if any
   table with `tenant_id` lacks RLS. Every new endpoint and table is added there.

### How to add RLS to a new table

In the migration that creates the table, at the end of `upgrade()`:

```python
from app.core.rls import disable_tenant_rls, enable_tenant_rls

op.execute(enable_tenant_rls("leads"))          # end of upgrade()
op.execute(disable_tenant_rls("leads"))         # start of downgrade()
```

### Exceptions (no RLS, on purpose)

| Table | Why |
| --- | --- |
| `users` | Sign-in looks a user up by email before the tenant is known. All user queries in code still go through the tenant filter. |
| `user_sessions` | Read on every request to validate the token, before the tenant context is trusted. Never exposed by an endpoint. |
| `audit_logs` | Written for platform events too (failed logins of unknown emails, Super Admin actions). Read endpoints filter by tenant. |
| `tenants` | The tenant table itself. Only Super Admin endpoints list it. |

### Platform and background work

Super Admin requests, Celery jobs and the seed script call `bypass_rls(session)` (or use
`session_scope(system=True)`), which sets `app.bypass_rls = 'on'` for that transaction only.
A Celery job that works for one builder must use `session_scope(tenant_id=...)` instead, so
RLS still protects it. Never call `bypass_rls` in a request handler for a builder user.

## Why not a database or schema per tenant

Builders are small (tens of users, thousands of leads). Per-tenant databases multiply
migrations, backups and connections for no benefit at this size, and make the agency-wide
Super Admin reports harder.

## Consequences

- Unique constraints include `tenant_id` (e.g. project code is unique per builder).
- Tenant data export (SRS FR-012) is a filtered dump by `tenant_id`.
- The Super Admin has no tenant and uses only `/platform/*` endpoints.
- Every migration that adds a tenant table must call `enable_tenant_rls()`; a test enforces it.
