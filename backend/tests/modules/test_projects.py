"""REFERENCE TESTS - every module needs at least these kinds of test:
happy path, validation, business rule, permission (403), and audit trail.
Cross-tenant checks live in tests/test_tenant_isolation.py.
"""

from app.modules.audit.models import AuditLog
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from tests.factories import auth_headers, make_project, make_tenant, make_user

URL = "/api/v1/projects"
VALID = {
    "name": "Shree Heights",
    "code": "sh-01",
    "project_type": "RESIDENTIAL",
    "rera_number": "pr/gj/gandhinagar/auda/raa01234",
    "city": "Gandhinagar",
    "state": "Gujarat",
    "total_land_area_acres": 2.50,
    "amenities": ["Gym", "Pool"],
}


def test_create_project(client: TestClient, db: Session) -> None:
    owner = make_user(db, make_tenant(db))

    response = client.post(URL, json=VALID, headers=auth_headers(db, owner))

    assert response.status_code == 201
    body = response.json()
    assert body["code"] == "SH-01"  # normalised to uppercase
    assert body["rera_number"] == "PR/GJ/GANDHINAGAR/AUDA/RAA01234"  # normalised too
    assert body["status"] == "UPCOMING"  # default
    assert float(body["total_land_area_acres"]) == 2.50
    audit = db.scalar(select(AuditLog).where(AuditLog.entity_id == body["id"]))
    assert audit is not None
    assert audit.action == "CREATE"
    assert audit.actor_id == owner.id


def test_code_is_unique_within_a_company(client: TestClient, db: Session) -> None:
    owner = make_user(db, make_tenant(db))
    client.post(URL, json=VALID, headers=auth_headers(db, owner))

    response = client.post(URL, json=VALID, headers=auth_headers(db, owner))

    assert response.status_code == 409
    assert response.json()["code"] == "conflict"


def test_same_code_is_fine_in_another_company(client: TestClient, db: Session) -> None:
    owner_a = make_user(db, make_tenant(db))
    owner_b = make_user(db, make_tenant(db))
    assert client.post(URL, json=VALID, headers=auth_headers(db, owner_a)).status_code == 201
    assert client.post(URL, json=VALID, headers=auth_headers(db, owner_b)).status_code == 201


def test_validation_errors_have_the_standard_shape(client: TestClient, db: Session) -> None:
    owner = make_user(db, make_tenant(db))
    bad = {**VALID, "pincode": "12", "possession_date": "2025-01-01", "launch_date": "2026-01-01"}

    response = client.post(URL, json=bad, headers=auth_headers(db, owner))

    assert response.status_code == 400  # SRS API-ERR: validation is 400, business rules 422
    body = response.json()
    assert body["error"] == "Validation failed"
    assert body["code"] == "validation_error"
    assert any(d["loc"][-1] == "pincode" for d in body["details"])
    assert all("input" not in d for d in body["details"])  # never echo submitted data back


def test_rera_number_is_mandatory(client: TestClient, db: Session) -> None:
    owner = make_user(db, make_tenant(db))
    without_rera = {k: v for k, v in VALID.items() if k != "rera_number"}

    response = client.post(URL, json=without_rera, headers=auth_headers(db, owner))

    assert response.status_code == 400  # SRS FR-013: name, location, RERA, type are required
    assert any(d["loc"][-1] == "rera_number" for d in response.json()["details"])


def test_list_filters_and_paginates(client: TestClient, db: Session) -> None:
    tenant = make_tenant(db)
    owner = make_user(db, tenant)
    for i in range(3):
        make_project(db, tenant, name=f"Residency {i}")
    make_project(db, tenant, name="Business Park", project_type="COMMERCIAL")

    page1 = client.get(URL, params={"size": 2}, headers=auth_headers(db, owner)).json()
    commercial = client.get(
        URL, params={"project_type": "COMMERCIAL"}, headers=auth_headers(db, owner)
    ).json()
    searched = client.get(URL, params={"search": "resid"}, headers=auth_headers(db, owner)).json()

    assert (page1["total"], page1["pages"], len(page1["items"])) == (4, 2, 2)
    assert [p["name"] for p in commercial["items"]] == ["Business Park"]
    assert searched["total"] == 3


def test_patch_changes_only_sent_fields_and_audits_the_diff(
    client: TestClient, db: Session
) -> None:
    tenant = make_tenant(db)
    owner = make_user(db, tenant)
    project = make_project(db, tenant, rera_number="OLD-00001")

    response = client.patch(
        f"{URL}/{project.id}", json={"status": "READY_TO_MOVE"}, headers=auth_headers(db, owner)
    )

    assert response.status_code == 200
    assert response.json()["status"] == "READY_TO_MOVE"
    assert response.json()["rera_number"] == "OLD-00001"  # untouched
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "UPDATE"))
    assert audit is not None
    assert audit.changes == {"status": {"from": "UPCOMING", "to": "READY_TO_MOVE"}}


def test_patch_updates_total_land_area(client: TestClient, db: Session) -> None:
    tenant = make_tenant(db)
    owner = make_user(db, tenant)
    project = make_project(db, tenant)

    response = client.patch(
        f"{URL}/{project.id}",
        json={"total_land_area_acres": 5.75},
        headers=auth_headers(db, owner),
    )

    assert response.status_code == 200
    assert response.json()["total_land_area_acres"] == "5.75"


def test_patch_cannot_put_possession_before_launch(client: TestClient, db: Session) -> None:
    tenant = make_tenant(db)
    owner = make_user(db, tenant)
    project = make_project(db, tenant, launch_date="2026-06-01")

    response = client.patch(
        f"{URL}/{project.id}",
        json={"possession_date": "2026-01-01"},
        headers=auth_headers(db, owner),
    )

    assert response.status_code == 422
    assert response.json()["code"] == "business_rule_violation"


def test_archive_hides_the_project_from_the_default_list(client: TestClient, db: Session) -> None:
    tenant = make_tenant(db)
    owner = make_user(db, tenant)
    project = make_project(db, tenant)

    assert client.delete(f"{URL}/{project.id}", headers=auth_headers(db, owner)).status_code == 204
    default_list = client.get(URL, headers=auth_headers(db, owner)).json()
    with_archived = client.get(
        URL, params={"include_archived": True}, headers=auth_headers(db, owner)
    ).json()

    assert default_list["total"] == 0
    assert with_archived["items"][0]["is_archived"] is True


def test_sales_executive_can_read_but_not_write(client: TestClient, db: Session) -> None:
    tenant = make_tenant(db)
    executive = make_user(db, tenant, "sales_executive")
    project = make_project(db, tenant)
    headers = auth_headers(db, executive)

    assert client.get(f"{URL}/{project.id}", headers=headers).status_code == 200
    assert client.post(URL, json=VALID, headers=headers).status_code == 403
    assert (
        client.patch(f"{URL}/{project.id}", json={"name": "X Y"}, headers=headers).status_code
        == 403
    )
    assert client.delete(f"{URL}/{project.id}", headers=headers).status_code == 403
    denied = db.scalars(select(AuditLog).where(AuditLog.action == "ACCESS_DENIED")).all()
    assert len(denied) == 3  # SRS FR-007: every refused attempt is logged


def test_requires_login(client: TestClient) -> None:
    assert client.get(URL).status_code == 401
