"""User management: SRS FR-002 (users), FR-003/FR-004 (roles), FR-006 (password policy)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.users.models import UserStatus
from tests.factories import auth_headers, make_tenant, make_user

NEW_EXEC = {
    "email": "New.Exec@Example.com",
    "first_name": "Riya",
    "last_name": "Shah",
    "password": "Strong-Pass-123",
    "role_slug": "sales_executive",
}


def test_owner_adds_a_sales_executive(client: TestClient, db: Session) -> None:
    owner = make_user(db, make_tenant(db))

    response = client.post("/api/v1/users", json=NEW_EXEC, headers=auth_headers(db, owner))

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new.exec@example.com"
    assert body["full_name"] == "Riya Shah"
    assert body["status"] == "ACTIVE"
    assert body["role"]["slug"] == "sales_executive"
    assert "hashed_password" not in body


def test_email_is_unique(client: TestClient, db: Session) -> None:
    owner = make_user(db, make_tenant(db))
    client.post("/api/v1/users", json=NEW_EXEC, headers=auth_headers(db, owner))

    again = client.post(
        "/api/v1/users",
        json={**NEW_EXEC, "email": "NEW.EXEC@example.com"},
        headers=auth_headers(db, owner),
    )

    assert again.status_code == 409


@pytest.mark.parametrize(
    "password",
    ["Sh0rt!", "alllowercase-1", "ALLUPPERCASE-1", "NoDigits-here", "NoSpecial123"],
)
def test_weak_passwords_are_rejected(client: TestClient, db: Session, password: str) -> None:
    owner = make_user(db, make_tenant(db))

    response = client.post(
        "/api/v1/users", json={**NEW_EXEC, "password": password}, headers=auth_headers(db, owner)
    )

    assert response.status_code == 400  # SRS FR-006: 8+ chars, upper, lower, digit, special
    assert response.json()["details"][0]["loc"][-1] == "password"


def test_names_cannot_contain_digits_or_markup(client: TestClient, db: Session) -> None:
    owner = make_user(db, make_tenant(db))

    response = client.post(
        "/api/v1/users",
        json={**NEW_EXEC, "first_name": "<script>"},
        headers=auth_headers(db, owner),
    )

    assert response.status_code == 400


def test_sales_executive_cannot_manage_users(client: TestClient, db: Session) -> None:
    executive = make_user(db, make_tenant(db), "sales_executive")

    response = client.post(
        "/api/v1/users",
        json={**NEW_EXEC, "role_slug": "owner"},
        headers=auth_headers(db, executive),
    )

    assert response.status_code == 403
    assert response.json()["code"] == "permission_denied"


def test_cannot_deactivate_yourself(client: TestClient, db: Session) -> None:
    owner = make_user(db, make_tenant(db))

    response = client.patch(
        f"/api/v1/users/{owner.id}", json={"status": "INACTIVE"}, headers=auth_headers(db, owner)
    )

    assert response.status_code == 422
    assert response.json()["code"] == "business_rule_violation"


@pytest.mark.parametrize("new_status", [UserStatus.SUSPENDED, UserStatus.INACTIVE])
def test_suspended_or_deactivated_user_is_signed_out_immediately(
    client: TestClient, db: Session, new_status: UserStatus
) -> None:
    tenant = make_tenant(db)
    owner = make_user(db, tenant)
    executive = make_user(db, tenant, "sales_executive")
    executive_headers = auth_headers(db, executive)

    response = client.patch(
        f"/api/v1/users/{executive.id}",
        json={"status": new_status},
        headers=auth_headers(db, owner),
    )

    assert response.status_code == 200
    assert response.json()["status"] == new_status
    assert client.get("/api/v1/auth/me", headers=executive_headers).status_code == 401


def test_role_change_is_audited(client: TestClient, db: Session) -> None:
    tenant = make_tenant(db)
    owner = make_user(db, tenant)
    executive = make_user(db, tenant, "sales_executive")

    client.patch(
        f"/api/v1/users/{executive.id}",
        json={"role_slug": "sales_manager"},
        headers=auth_headers(db, owner),
    )

    entry = db.scalar(select(AuditLog).where(AuditLog.action == "UPDATE"))
    assert entry is not None
    assert entry.entity_id == str(executive.id)
    assert entry.changes["role"] == {"from": "sales_executive", "to": "sales_manager"}


def test_list_filters_by_status(client: TestClient, db: Session) -> None:
    tenant = make_tenant(db)
    owner = make_user(db, tenant)
    make_user(db, tenant, "sales_executive", status=UserStatus.SUSPENDED)

    body = client.get(
        "/api/v1/users", params={"status": "SUSPENDED"}, headers=auth_headers(db, owner)
    ).json()

    assert body["total"] == 1
    assert body["items"][0]["status"] == "SUSPENDED"


def test_roles_list_has_the_srs_default_roles(client: TestClient, db: Session) -> None:
    owner = make_user(db, make_tenant(db))

    roles = client.get("/api/v1/roles", headers=auth_headers(db, owner)).json()

    assert {r["slug"] for r in roles} == {
        "owner",
        "project_manager",
        "sales_manager",
        "sales_executive",
        "marketing_manager",
        "social_media_executive",
        "accounts_manager",
        "channel_partner",
    }
