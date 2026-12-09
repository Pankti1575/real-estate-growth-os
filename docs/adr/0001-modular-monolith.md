# ADR 0001: One FastAPI app, split into modules (modular monolith)

Status: accepted · December 2026

## Decision

Build the backend as one FastAPI application and one PostgreSQL database, organised into
modules (`app/modules/<area>/`). Each module owns its tables, schemas, service and router.

## Why

- One developer (plus one junior) cannot run and debug a set of microservices well.
- Most Phase 1 features cross areas in one transaction (booking a unit changes inventory, the
  lead stage and the audit log). One database makes that a single commit.
- One deployable unit fits the VPS budget.

## Rules that keep the option to split later

- A module reads another module's data through that module's service functions where practical.
- No circular imports between modules' services.
- Background jobs live with their module (`tasks.py`).

## Revisit when

A module needs to scale or deploy independently (likely candidates: WhatsApp messaging,
ad-platform sync in Phase 2).
