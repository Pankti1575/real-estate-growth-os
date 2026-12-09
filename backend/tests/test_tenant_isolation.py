"""One builder must never see or change another builder's data.

Two layers are tested here:
1. API layer: services filter by tenant (`scoped()` / `get_scoped()`).
2. Database layer: PostgreSQL row-level security on every tenant table, so even a
   forgotten filter or a raw SQL query cannot read another builder's rows.

EVERY tenant-owned endpoint gets a row in CASES. When you build a module, add its
GET-by-id / PATCH / DELETE (and any action endpoints) here before the PR is merged.
A record that belongs to another tenant must answer 404 - exactly like a record that
does not exist - so nobody can probe for other builders' IDs.
"""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, set_tenant_context
from app.modules.tenants.models import Tenant
from tests.factories import auth_headers, make_project, make_tenant, make_user

# (name, factory that creates the victim's record, list of (method, path template, json body))
Case = tuple[str, Callable[[Session, Tenant], Any], list[tuple[str, str, dict[str, Any] | None]]]

CASES: list[Case] = [
    (
        "project",
        make_project,
        [
            ("GET", "/api/v1/projects/{id}", None),
            ("PATCH", "/api/v1/projects/{id}", {"name": "Hijacked"}),
            ("DELETE", "/api/v1/projects/{id}", None),
        ],
    ),
]


@pytest.mark.parametrize(("name", "factory", "calls"), CASES, ids=[c[0] for c in CASES])
def test_other_tenants_records_look_like_they_do_not_exist(
    client: TestClient, db: Session, name: str, factory: Callable, calls: list
) -> None:
    victim_tenant = make_tenant(db)
    record = factory(db, victim_tenant)
    attacker = make_user(db, make_tenant(db), "owner")  # full permissions, wrong company

    for method, path, body in calls:
        response = client.request(
            method, path.format(id=record.id), json=body, headers=auth_headers(db, attacker)
        )
        assert response.status_code == 404, f"{method} {path} leaked a {name}"


def test_lists_only_show_your_own_company(client: TestClient, db: Session) -> None:
    tenant_a, tenant_b = make_tenant(db), make_tenant(db)
    make_project(db, tenant_a, name="A's project")
    make_project(db, tenant_b, name="B's project")
    owner_a = make_user(db, tenant_a)

    names = [
        p["name"]
        for p in client.get("/api/v1/projects", headers=auth_headers(db, owner_a)).json()["items"]
    ]

    assert names == ["A's project"]


def test_users_list_only_shows_your_own_company(client: TestClient, db: Session) -> None:
    tenant_a, tenant_b = make_tenant(db), make_tenant(db)
    owner_a = make_user(db, tenant_a)
    make_user(db, tenant_b, "sales_executive")

    body = client.get("/api/v1/users", headers=auth_headers(db, owner_a)).json()

    assert [u["id"] for u in body["items"]] == [str(owner_a.id)]


# --- Database layer: row-level security -------------------------------------------------
# Every table with a tenant_id column, except `users` (login looks a user up by email
# before the tenant is known) and `audit_logs` / `user_sessions` (written by the platform).
RLS_TABLES = ["roles", "projects"]


@pytest.mark.parametrize("table", RLS_TABLES)
def test_raw_sql_only_sees_the_current_tenant(db: Session, table: str) -> None:
    tenant_a, tenant_b = make_tenant(db), make_tenant(db)
    make_project(db, tenant_a)
    make_project(db, tenant_b)

    with SessionLocal() as session:
        set_tenant_context(session, tenant_a.id)
        tenant_ids = set(session.scalars(text(f"SELECT tenant_id FROM {table}")))  # noqa: S608

    assert tenant_ids == {tenant_a.id}


@pytest.mark.parametrize("table", RLS_TABLES)
def test_no_tenant_context_means_no_rows(db: Session, table: str) -> None:
    make_project(db, make_tenant(db))

    with SessionLocal() as session:  # forgot to set a tenant: fail closed, not open
        count = session.scalar(text(f"SELECT count(*) FROM {table}"))  # noqa: S608

    assert count == 0


def test_cannot_write_a_row_into_another_tenant(db: Session) -> None:
    tenant_a, tenant_b = make_tenant(db), make_tenant(db)
    project = make_project(db, tenant_b)

    with SessionLocal() as session:
        set_tenant_context(session, tenant_a.id)
        updated = session.execute(
            text("UPDATE projects SET name = 'Hijacked' WHERE id = :id"), {"id": project.id}
        ).rowcount
        session.commit()

    assert updated == 0


def test_every_tenant_table_has_rls_enabled_and_forced(db: Session) -> None:
    rows = db.execute(
        text(
            "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity FROM pg_class c "
            "JOIN information_schema.columns col ON col.table_name = c.relname "
            "WHERE col.column_name = 'tenant_id' AND col.table_schema = 'public' "
            "AND c.relkind = 'r'"
        )
    ).all()
    exempt = {"users", "audit_logs", "user_sessions"}

    missing = [r.relname for r in rows if r.relname not in exempt and not (r[1] and r[2])]

    assert missing == [], f"Add enable_tenant_rls() to the migration for: {missing}"
