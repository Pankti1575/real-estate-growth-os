# ADR 0003: Synchronous SQLAlchemy sessions, Celery for background work

Status: accepted · December 2026

## Decision

- Endpoints are plain `def` functions using synchronous SQLAlchemy 2.0 sessions (psycopg 3).
  FastAPI runs them in its thread pool.
- Anything slow or scheduled (imports, reminders, escalations, daily reports, calls to WhatsApp
  or Meta) runs in Celery workers, with Celery Beat as the scheduler and Redis as the broker.

## Why

- Async SQLAlchemy adds traps for a first-time FastAPI developer (lazy loading raises
  `MissingGreenlet`, sessions shared across tasks) with little gain for a CRM whose requests are
  short database queries. The official FastAPI full-stack template also uses sync sessions.
- The same session code works unchanged inside Celery tasks.
- Slow external calls never sit inside a request: they go to the queue.

## Revisit when

An endpoint must hold many slow external calls open at once (e.g. a live chat gateway). That
endpoint can be `async def` with its own async client without changing the rest.
