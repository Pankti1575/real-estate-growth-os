# Adding a module

A module is one business area: leads, follow-ups, site visits, bookings... Every module has the
same shape as `projects`, the reference module. When in doubt, open the matching projects file
and copy its pattern. This guide uses **leads** as the example.

## Backend: `backend/app/modules/leads/`

| File | Holds | Must not hold |
| --- | --- | --- |
| `models.py` | SQLAlchemy tables (`class Lead(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base)`) | business logic |
| `schemas.py` | Pydantic `LeadCreate`, `LeadUpdate`, `LeadRead`, `LeadFilters` | database access |
| `service.py` | business rules and queries: `list_leads(db, ctx, ...)`, `create_lead(...)` | `Request`, `HTTPException` |
| `router.py` | endpoints: permission + parse input + call ONE service function | queries, rules |
| `tasks.py` | Celery jobs for this module (only if it has any) | request code |

### Steps

1. **Model.** Create `models.py`. Inherit `TenantMixin` for anything a builder owns. Use
   `str_enum(MyEnum)` for status-like columns with **UPPER_SNAKE_CASE** values
   (`NEW`, `SITE_VISIT_SCHEDULED`; SRS 2.4), `Numeric(14, 2)` for money (never float),
   `DateTime(timezone=True)` for timestamps. Add an `index=True` to columns you filter on.
   Values a builder configures (lead sources, unit types, lost reasons) are **master data
   rows**, not Python enums: the SRS lets each builder edit them.
2. **Register the model.** Add one import line to `app/models.py`.
3. **Migration.** `make migration m="add leads table"`. Open the generated file in
   `migrations/versions/` and read it: autogenerate misses renames and data changes.
   **Add row-level security by hand** for every new tenant table: `op.execute(enable_tenant_rls("leads"))`
   at the end of `upgrade()` and `op.execute(disable_tenant_rls("leads"))` at the start of
   `downgrade()` (see `docs/adr/0002-multi-tenancy.md`). Then `make migrate`, and check
   `alembic downgrade -1` followed by `make migrate` works.
4. **Permissions.** Add new permission strings to `app/core/permissions.py` (class `P`) and to the
   right roles in `DEFAULT_ROLES`. Mirror them in `frontend/src/constants/permissions.ts`.
5. **Schemas.** Create/Update/Read/Filters, with `Field(...)` limits that match the columns.
   `Update` has every field optional; the service applies `model_dump(exclude_unset=True)`.
6. **Service.** Start every query with `scoped(Lead, ctx)`; load single rows with
   `get_scoped(db, Lead, lead_id, ctx)` (RLS is the safety net, not a reason to skip the
   filter). Raise `NotFoundError` (404), `ConflictError` (409), `BusinessRuleError` (422, a
   rule the input broke). Pydantic rejects malformed input before your code runs (400). Call
   `audit.record(...)` with an UPPER_SNAKE action (`CREATE`, `UPDATE`, `ASSIGN`, `STATUS_CHANGE`),
   then `db.commit()` once. Never log a phone number or email yourself without thinking:
   the logger masks them, but keep personal data out of log messages anyway.
7. **Router.** `router = APIRouter(prefix="/leads", tags=["leads"])`, dependencies
   `Annotated[AuthContext, Depends(require(P.LEADS_READ))]`. Mount it in `app/api/router.py`.
8. **Tests.** `tests/modules/test_leads.py` with at least: happy path, validation error (400),
   business rule (422), permission denied (403), audit row written. Get a signed-in user with
   `auth_headers(db, user)`. Add a `make_lead` factory to `tests/factories.py`, a row to
   `CASES` and the table name to `RLS_TABLES` in `tests/test_tenant_isolation.py`.
9. **Background job (if needed).** Write it in `tasks.py`, add `"app.modules.leads.tasks"` to
   `include` in `app/workers/celery_app.py`, and a `beat_schedule` entry if it runs on a timer.
   Jobs must be safe to run twice.

## Frontend: `frontend/src/modules/leads/`

| File | Holds |
| --- | --- |
| `types.ts` | TypeScript mirror of the Pydantic schemas + option lists for selects |
| `api.ts` | one function per endpoint, using `http` from `@/api/http` |
| `LeadListView.vue` | list page: filters, server-side pagination, all five states |
| `LeadFormDialog.vue` | create/edit dialog with inline validation |
| `LeadDetailView.vue` | one record |

### Steps

1. `types.ts` and `api.ts` first; copy from `modules/projects/`.
2. Screens: copy `ProjectListView.vue` and adapt. Every screen that loads data uses `useRequest`
   and shows loading (skeleton), error (`ErrorState` with retry), empty (`EmptyState` with an
   action) and the data.
3. Routes: add to `src/router/index.ts` with `meta.permission`.
4. Menu: add an entry to `src/layouts/navigation.ts` with the same permission.
5. Hide buttons the user can't use: `v-if="auth.can(P.LEADS_EDIT)"`. The backend still checks.
6. Errors: every API error is `{ "error": "message", "code": "..." }`. `ApiError.fieldErrors()`
   turns a 400 into a field -> message map for showing errors under inputs.

## Before you open the PR

Run `make lint` and `make test`, then fill in the checklist in the PR template.
