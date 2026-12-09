# Real Estate Growth OS

Multi-tenant CRM, sales and marketing platform for real estate builders, by Previa Softwares.

| Part | Stack |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL 16 |
| Background jobs | Celery 5 + Redis 7 (worker + beat scheduler) |
| Frontend | Vue 3 + TypeScript + Vite, Pinia, Vue Router, PrimeVue |
| Serving | nginx: built Vue files + reverse proxy for `/api` |

## Run it locally (first time, about 10 minutes)

You need: Python 3.12+, Node 22+, Docker Desktop, `make`. On Windows, use WSL2 (Ubuntu) for all of this.

```bash
make setup          # virtualenv, pip + npm packages, backend/.env, git hooks
make db-up          # Postgres + Redis in Docker (also creates the growth_app DB role)
make migrate        # create the tables (as the owner role) and grant growth_app access
make seed           # demo company, users and projects
```

Then, in three terminals:

```bash
make api            # FastAPI on http://localhost:8000  (API docs: http://localhost:8000/docs)
make web            # Vue on http://localhost:5173
make worker         # Celery worker (only needed when you work on background jobs)
```

Open http://localhost:5173 and sign in as `owner@demo-builders.example.com` / `Growth@12345`.
`make seed` prints every demo login (owner, project manager, sales manager, executives, marketing).

Check everything works: `make test` and `make lint` should both pass.

Already had a database volume from an older copy of this repo? Run `make db-app-role` once
(the app now connects as `growth_app`, see below), then `make migrate`.

## Repository layout

```text
growth-os/
├── backend/                 FastAPI app (see backend/README.md)
│   ├── app/
│   │   ├── main.py          app factory: middleware, error handlers, routers
│   │   ├── core/            shared plumbing: config, db, auth deps, permissions, tenancy, pagination
│   │   ├── modules/         one folder per business area (projects is the reference module)
│   │   ├── api/router.py    mounts every module router under /api/v1
│   │   ├── models.py        imports every model so Alembic sees it
│   │   └── workers/         Celery app + beat schedule
│   ├── migrations/          Alembic migrations
│   ├── scripts/seed.py      demo data
│   └── tests/               pytest, real Postgres
├── frontend/                Vue 3 app
│   └── src/
│       ├── api/             axios client with token refresh, shared API types
│       ├── stores/          Pinia stores (auth)
│       ├── router/          routes + permission guard
│       ├── layouts/         app shell and sidebar menu
│       ├── components/      shared UI: PageHeader, EmptyState, ErrorState
│       ├── composables/     useRequest (loading / error / data)
│       ├── modules/         one folder per business area, mirrors backend/app/modules
│       └── utils/           formatting (dates in IST, ₹ amounts)
├── docs/                    how-tos and architecture decision records
├── infra/postgres/init/     creates the growth_app database role on first start
├── .github/                 CI workflow and PR checklist
├── docker-compose.yml       db + redis for dev; whole stack with --profile full
└── Makefile                 every command you need: run `make`
```

## Working rules

- Read `docs/adding-a-module.md` before building your first module.
- Every builder-owned table has `tenant_id`, row-level security (`enable_tenant_rls()` in its
  migration), and every query goes through `scoped()`. No exceptions.
- Every endpoint declares its permission with `require(P.…)`. Refused requests are audited.
- API errors are always `{"error": "...", "code": "..."}`: 400 bad input, 401 not signed in,
  403 not allowed, 404 not found (also for other builders' records), 409 duplicate,
  422 business rule, 429 rate limited.
- Status values are UPPER_SNAKE_CASE (`READY_TO_MOVE`), dates ISO 8601, money in ₹ as
  `Numeric(14, 2)`, times stored in UTC and shown in IST.
- One task = one branch = one or more small PRs into `main`. CI must be green to merge.
- PrimeVue is pinned to 4.5.x (MIT). Do not upgrade to PrimeVue 5: it is under a commercial
  "PrimeUI" licence that needs a licence key, which would complicate handing the code to clients.
- Branch names: `feat/T-13-lead-model`, `fix/T-13-duplicate-phone`. Commit messages: `feat(leads): add lead model and CRUD API`.

## Security built in (SRS section 8)

| Control | Where |
| --- | --- |
| Sessions: 60-minute access token, rotating refresh cookie, 30-minute idle timeout, 12 h (or 30 days with "keep me signed in") | `app/modules/auth/service.py`, `app/core/deps.py` |
| Lockout after 5 failed sign-ins for 30 minutes; owners can unlock | `auth/service.py`, `POST /users/{id}/unlock` |
| Password policy: 8+ characters, upper, lower, digit, special | `app/core/validators.py` |
| CSRF header on cookie-based calls (`/auth/refresh`, `/auth/logout`) | `auth/router.py`, `frontend/src/api/http.ts` |
| Rate limit 100 requests/minute per user, API key or IP | `app/core/ratelimit.py` |
| Tenant isolation in code, in PostgreSQL (RLS) and in tests | `docs/adr/0002-multi-tenancy.md` |
| Audit log with IP and user agent for sign-ins, changes and refused access | `app/modules/audit/` |
| Emails and phone numbers masked in logs | `app/core/logging.py` |
| Security headers and CSP | `app/core/middleware.py`, `frontend/nginx/security-headers.conf` |

## Docs

- `docs/adding-a-module.md` — step-by-step recipe for a new module, backend and frontend
- `docs/adr/` — why the architecture is the way it is
