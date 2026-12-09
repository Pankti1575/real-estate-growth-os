## Task

T-__ : <!-- task title from the plan -->

## What changed

<!-- 2-4 lines. What a reviewer should look at first. -->

## How I tested it

<!-- Commands you ran, screens you clicked through. Screenshot for UI changes. -->

## Checklist

- [ ] Every query on a tenant-owned table uses `scoped()` / `get_scoped()`
- [ ] Every new endpoint declares a permission with `require(P.…)`
- [ ] New tenant-owned endpoints are added to `tests/test_tenant_isolation.py`
- [ ] New tenant tables get `enable_tenant_rls()` in their migration (and in `RLS_TABLES`)
- [ ] Writes call `audit.record(...)` before `db.commit()`
- [ ] Migration created with `make migration`, reviewed by hand, and `alembic downgrade -1` works
- [ ] Tests cover: happy path, validation error (400), business rule (422), permission denied (403)
- [ ] Status values are UPPER_SNAKE_CASE; no phone numbers or emails written into log messages
- [ ] Screens handle loading, empty, error and data states
- [ ] `make lint` and `make test` pass locally
- [ ] No secrets, `.env` files or real customer data in the diff
