# Growth OS — backend

FastAPI + SQLAlchemy 2.0 + PostgreSQL + Celery/Redis. See the repository README for the full
setup; the short version, from this folder:

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head                                     # runs as MIGRATION_DATABASE_URL (owner)
python -m scripts.seed
uvicorn app.main:app --reload --no-access-log            # http://localhost:8000/docs
pytest                                                   # needs Postgres + Redis running
```

Two database URLs, on purpose: `DATABASE_URL` is the `growth_app` role the API and workers use
(row-level security applies to it), `MIGRATION_DATABASE_URL` is the owner role used only by
Alembic. Health checks: `GET /health` (process is up) and `GET /ready` (database and Redis
reachable).

## Layout

| Path | What lives there |
| --- | --- |
| `app/main.py` | App factory: middleware, error handlers, routers |
| `app/core/` | Shared plumbing: settings, DB session + RLS context, auth, permissions, tenancy, pagination, rate limit, logging |
| `app/modules/<name>/` | One folder per business area: `models`, `schemas`, `service`, `router`, `tasks` |
| `app/modules/projects/` | **Reference module.** Copy its shape for every new module |
| `app/api/router.py` | Mounts every module router under `/api/v1` |
| `app/models.py` | Imports every model so Alembic sees it |
| `app/workers/celery_app.py` | Celery app and the beat schedule |
| `migrations/` | Alembic migrations (one file per schema change) |
| `scripts/seed.py` | Demo data for local and staging |
| `tests/` | Pytest suite against a real Postgres test DB |

Adding a module: follow `docs/adding-a-module.md` in the repository root.
