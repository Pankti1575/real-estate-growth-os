"""Platform (Super Admin) onboarding of builder companies: SRS FR-009, FR-010."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import ALL_TENANT_PERMISSIONS, DEFAULT_ROLES
from app.modules.users.models import Role
from tests.factories import auth_headers, make_tenant, make_user

URL = "/api/v1/platform/tenants"
NEW_TENANT = {
    "name": "Shree Developers",
    "slug": "shree-dev",
    "address": "Sector 11, Gandhinagar",
    "owner_first_name": "Shree",
    "owner_last_name": "Owner",
    "owner_email": "owner@shree.example.com",
    "owner_password": "Very-Secret-123",
}


def test_super_admin_onboards_a_builder(client: TestClient, db: Session) -> None:
    admin = make_user(db, None)

    response = client.post(URL, json=NEW_TENANT, headers=auth_headers(db, admin))

    assert response.status_code == 201
    body = response.json()
    assert (body["status"], body["timezone"], body["currency"]) == ("ACTIVE", "Asia/Kolkata", "INR")
    roles = db.scalar(select(func.count()).select_from(Role).where(Role.tenant_id == body["id"]))
    assert roles == len(DEFAULT_ROLES)

    login = client.post(
        "/api/v1/auth/login",
        json={"email": NEW_TENANT["owner_email"], "password": NEW_TENANT["owner_password"]},
    )
    assert login.status_code == 200
    assert set(login.json()["user"]["permissions"]) == ALL_TENANT_PERMISSIONS


def test_owner_password_must_meet_the_policy(client: TestClient, db: Session) -> None:
    admin = make_user(db, None)

    response = client.post(
        URL, json={**NEW_TENANT, "owner_password": "password"}, headers=auth_headers(db, admin)
    )

    assert response.status_code == 400


def test_slug_must_be_unique(client: TestClient, db: Session) -> None:
    admin = make_user(db, None)
    make_tenant(db, slug="shree-dev")

    response = client.post(URL, json=NEW_TENANT, headers=auth_headers(db, admin))

    assert response.status_code == 409


def test_builder_owner_cannot_use_platform_endpoints(client: TestClient, db: Session) -> None:
    owner = make_user(db, make_tenant(db), "owner")
    assert client.get(URL, headers=auth_headers(db, owner)).status_code == 403


def test_super_admin_cannot_use_tenant_endpoints(client: TestClient, db: Session) -> None:
    admin = make_user(db, None)
    assert client.get("/api/v1/projects", headers=auth_headers(db, admin)).status_code == 403


def test_suspending_a_tenant_blocks_its_users(client: TestClient, db: Session) -> None:
    admin = make_user(db, None)
    tenant = make_tenant(db)
    owner = make_user(db, tenant)
    owner_headers = auth_headers(db, owner)

    response = client.patch(
        f"{URL}/{tenant.id}/status", json={"status": "SUSPENDED"}, headers=auth_headers(db, admin)
    )

    assert response.status_code == 200
    assert client.get("/api/v1/projects", headers=owner_headers).status_code == 403
