# Everyday commands. Run `make` or `make help` to list them.
# Backend commands expect the virtualenv in backend/.venv (created by `make setup`).

.DEFAULT_GOAL := help
PY := backend/.venv/bin/python
BACKEND := cd backend &&
VENV := . .venv/bin/activate &&

help: ## List commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

setup: ## First-time setup: venv, Python + npm packages, .env files, git hooks
	cd backend && python3 -m venv .venv && $(VENV) pip install -e ".[dev]"
	test -f backend/.env || cp backend/.env.example backend/.env
	cd frontend && npm install
	backend/.venv/bin/pre-commit install

db-up: ## Start Postgres and Redis in Docker
	docker compose up -d db redis

db-app-role: ## Create/refresh the growth_app database role (needed once on an old volume)
	docker compose exec -T db sh /docker-entrypoint-initdb.d/01-app-role.sh

db-down: ## Stop Postgres and Redis (data is kept)
	docker compose stop db redis

migrate: ## Apply all migrations
	$(BACKEND) $(VENV) alembic upgrade head

migration: ## Create a migration from model changes: make migration m="add leads table"
	@test -n "$(m)" || (echo 'usage: make migration m="what changed"' && exit 1)
	$(BACKEND) $(VENV) alembic revision --autogenerate -m "$(m)"

seed: ## Load demo company, users and projects
	$(BACKEND) $(VENV) python -m scripts.seed

api: ## Run FastAPI with auto-reload on :8000 (docs at /docs)
	$(BACKEND) $(VENV) uvicorn app.main:app --reload --no-access-log

worker: ## Run the Celery worker
	$(BACKEND) $(VENV) celery -A app.workers.celery_app worker --loglevel=info

beat: ## Run the Celery scheduler
	$(BACKEND) $(VENV) celery -A app.workers.celery_app beat --loglevel=info

web: ## Run the Vue dev server on :5173
	cd frontend && npm run dev

test: ## Run backend and frontend tests
	$(BACKEND) $(VENV) pytest
	cd frontend && npm test

lint: ## Lint and format-check everything (same checks as CI)
	$(BACKEND) $(VENV) ruff check . && ruff format --check .
	cd frontend && npm run lint:check && npm run type-check

format: ## Auto-fix lint and formatting
	$(BACKEND) $(VENV) ruff check . --fix && ruff format .
	cd frontend && npm run lint && npm run format

up: ## Run the whole stack in Docker on :8080
	docker compose --profile full up -d --build

down: ## Stop the whole stack
	docker compose --profile full down

.PHONY: help setup db-up db-down migrate migration seed api worker beat web test lint format up down
