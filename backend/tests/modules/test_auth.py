"""Authentication and sessions: SRS FR-001, FR-005, FR-007, FR-008, SEC-AUTH-004/006/007."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.tenants.models import TenantStatus
from app.modules.users.models import UserStatus
from tests.factories import PASSWORD, auth_headers, make_session, make_tenant, make_user

LOGIN = "/api/v1/auth/login"


def _login(client: TestClient, email: str, password: str = PASSWORD, **extra: object):
    return client.post(LOGIN, json={"email": email, "password": password, **extra})


def _csrf(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("csrf_token") or ""}


def _actions(db: Session) -> list[str]:
    db.expire_all()
    return list(db.scalars(select(AuditLog.action).order_by(AuditLog.created_at)))


def test_login_returns_token_user_and_cookies(client: TestClient, db: Session) -> None:
    user = make_user(db, make_tenant(db), "sales_manager")

    response = _login(client, user.email.upper())  # email is case-insensitive

    assert response.status_code == 200
    body = response.json()
    assert body["expires_in"] == 3600  # API-SEC-003: access token lasts 1 hour
    assert body["user"]["role"]["slug"] == "sales_manager"
    assert body["user"]["tenant"]["timezone"] == "Asia/Kolkata"
    assert "leads:assign" in body["user"]["permissions"]
    assert {"refresh_token", "csrf_token"} <= set(response.cookies.keys())


def test_login_is_audited_with_ip_and_user_agent(client: TestClient, db: Session) -> None:
    user = make_user(db, make_tenant(db))

    client.post(
        LOGIN,
        json={"email": user.email, "password": PASSWORD},
        headers={"User-Agent": "pytest-browser"},
    )

    entry = db.scalar(select(AuditLog).where(AuditLog.action == "LOGIN"))
    assert entry is not None
    assert entry.actor_id == user.id
    assert entry.ip_address  # FR-008: IP and user agent on every auth event
    assert entry.user_agent == "pytest-browser"


def test_wrong_password_and_unknown_email_get_the_same_answer(
    client: TestClient, db: Session
) -> None:
    user = make_user(db, make_tenant(db))

    wrong_password = _login(client, user.email, "Nope-nope-1!")
    unknown_email = _login(client, "nobody@example.com")

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert wrong_password.json()["error"] == "Invalid email or password"
    assert _actions(db).count("LOGIN_FAILED") == 2


def test_five_failed_attempts_lock_the_account(client: TestClient, db: Session) -> None:
    user = make_user(db, make_tenant(db))

    answers = [_login(client, user.email, "Wrong-pass-1!").status_code for _ in range(5)]
    with_right_password = _login(client, user.email)

    assert answers == [401, 401, 401, 401, 403]  # AC-003: the 5th failure locks it
    assert with_right_password.status_code == 403
    assert with_right_password.json()["code"] == "account_locked"
    assert "ACCOUNT_LOCKED" in _actions(db)


def test_lock_expires_after_30_minutes(client: TestClient, db: Session) -> None:
    user = make_user(db, make_tenant(db))
    user.locked_until = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()

    assert _login(client, user.email).status_code == 200


def test_owner_can_unlock_a_locked_user(client: TestClient, db: Session) -> None:
    tenant = make_tenant(db)
    owner = make_user(db, tenant)
    executive = make_user(db, tenant, "sales_executive")
    executive.locked_until = datetime.now(UTC) + timedelta(minutes=30)
    db.commit()

    response = client.post(f"/api/v1/users/{executive.id}/unlock", headers=auth_headers(db, owner))

    assert response.status_code == 200
    assert _login(client, executive.email).status_code == 200


def test_inactive_and_invited_users_cannot_sign_in(client: TestClient, db: Session) -> None:
    tenant = make_tenant(db)
    inactive = make_user(db, tenant, status=UserStatus.INACTIVE)
    invited = make_user(db, tenant, status=UserStatus.INVITED)

    inactive_answer = _login(client, inactive.email)

    assert inactive_answer.status_code == 403
    assert inactive_answer.json()["error"] == "Account inactive."
    assert _login(client, invited.email).status_code == 401


def test_suspended_company_cannot_sign_in_or_use_old_tokens(
    client: TestClient, db: Session
) -> None:
    tenant = make_tenant(db)
    user = make_user(db, tenant)
    headers = auth_headers(db, user)
    tenant.status = TenantStatus.SUSPENDED
    db.commit()

    assert _login(client, user.email).status_code == 403
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 403


def test_refresh_needs_the_csrf_header(client: TestClient, db: Session) -> None:
    user = make_user(db, make_tenant(db))
    _login(client, user.email)  # TestClient keeps the cookies

    without_header = client.post("/api/v1/auth/refresh")
    with_header = client.post("/api/v1/auth/refresh", headers=_csrf(client))

    assert without_header.status_code == 403
    assert with_header.status_code == 200
    assert with_header.json()["user"]["email"] == user.email


def test_replaying_an_old_refresh_token_ends_the_session(client: TestClient, db: Session) -> None:
    user = make_user(db, make_tenant(db))
    login = _login(client, user.email)
    access = login.json()["access_token"]
    old_refresh = client.cookies.get("refresh_token")
    client.post("/api/v1/auth/refresh", headers=_csrf(client))  # rotates the refresh token

    client.cookies.clear()  # an attacker replays the stolen, already-used refresh token
    reused = client.post(
        "/api/v1/auth/refresh",
        headers={"Cookie": f"refresh_token={old_refresh}; csrf_token=x", "X-CSRF-Token": "x"},
    )

    assert reused.status_code == 401
    assert "REFRESH_REUSED" in _actions(db)
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 401  # the whole session is gone, not just that token


def test_session_expires_after_30_idle_minutes(client: TestClient, db: Session) -> None:
    user = make_user(db, make_tenant(db))
    session = make_session(db, user)
    headers = auth_headers(db, user, session)
    session.last_activity_at = datetime.now(UTC) - timedelta(minutes=31)
    db.commit()

    response = client.get("/api/v1/auth/me", headers=headers)

    assert response.status_code == 401
    assert response.json()["error"] == "Session expired, please sign in again"


def test_remember_me_keeps_the_session_for_30_days(client: TestClient, db: Session) -> None:
    user = make_user(db, make_tenant(db))

    normal = _login(client, user.email)
    remembered = _login(client, user.email, remember_me=True)

    assert "Max-Age=43200" in normal.headers["set-cookie"]  # 12 hours
    assert "Max-Age=2592000" in remembered.headers["set-cookie"]  # 30 days


def test_logout_ends_the_session_immediately(client: TestClient, db: Session) -> None:
    user = make_user(db, make_tenant(db))
    access = _login(client, user.email).json()["access_token"]
    headers = {"Authorization": f"Bearer {access}"}

    assert client.post("/api/v1/auth/logout", headers=_csrf(client)).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert "LOGOUT" in _actions(db)


def test_logout_all_ends_every_session(client: TestClient, db: Session) -> None:
    user = make_user(db, make_tenant(db))
    first, second = auth_headers(db, user), auth_headers(db, user)

    assert client.post("/api/v1/auth/logout-all", headers=first).status_code == 204
    assert client.get("/api/v1/auth/me", headers=second).status_code == 401


def test_token_for_a_revoked_session_is_rejected(client: TestClient, db: Session) -> None:
    user = make_user(db, make_tenant(db))
    revoked = make_session(db, user, revoked_at=datetime.now(UTC))

    response = client.get("/api/v1/auth/me", headers=auth_headers(db, user, revoked))

    assert response.status_code == 401


def test_garbage_token_is_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"})

    assert response.status_code == 401
    assert response.json() == {"error": "Invalid or expired token", "code": "not_authenticated"}
