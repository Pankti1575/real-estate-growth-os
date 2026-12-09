"""Small helpers to create test data. Add a `make_<entity>` here for every new module.

Pass the `db` fixture (row-level security bypassed) to every helper.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.security import create_token, hash_password
from app.modules.auth.models import UserSession
from app.modules.projects.models import Project, ProjectType
from app.modules.tenants.models import Tenant
from app.modules.tenants.service import create_default_roles
from app.modules.users.models import Role, User, UserStatus

PASSWORD = "Correct-Horse-9"
_PASSWORD_HASH = hash_password(PASSWORD)  # hashing is slow on purpose; do it once


def make_tenant(db: Session, slug: str | None = None) -> Tenant:
    slug = slug or f"builder-{uuid.uuid4().hex[:8]}"
    tenant = Tenant(name=slug.replace("-", " ").title(), slug=slug)
    db.add(tenant)
    db.flush()
    create_default_roles(db, tenant.id)
    db.commit()
    return tenant


def make_user(
    db: Session,
    tenant: Tenant | None,
    role_slug: str = "owner",
    email: str | None = None,
    status: UserStatus = UserStatus.ACTIVE,
) -> User:
    role = None
    if tenant is not None:
        role = db.query(Role).filter_by(tenant_id=tenant.id, slug=role_slug).one()
    user = User(
        tenant_id=tenant.id if tenant else None,
        role_id=role.id if role else None,
        email=email or f"{role_slug}-{uuid.uuid4().hex[:8]}@example.com",
        first_name="Test",
        last_name=role_slug.replace("_", " ").title(),
        hashed_password=_PASSWORD_HASH,
        status=status,
        is_super_admin=tenant is None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def make_project(db: Session, tenant: Tenant, **overrides: Any) -> Project:
    fields: dict[str, Any] = {
        "name": "Shree Heights",
        "code": f"P-{uuid.uuid4().hex[:6].upper()}",
        "project_type": ProjectType.RESIDENTIAL,
        "rera_number": "PR/GJ/TEST/0001",
        "city": "Gandhinagar",
        "state": "Gujarat",
    }
    fields.update(overrides)
    project = Project(tenant_id=tenant.id, **fields)
    db.add(project)
    db.commit()
    return project


def make_session(db: Session, user: User, **overrides: Any) -> UserSession:
    now = datetime.now(UTC)
    fields: dict[str, Any] = {
        "user_id": user.id,
        "tenant_id": user.tenant_id,
        "refresh_jti": uuid.uuid4().hex,
        "last_activity_at": now,
        "expires_at": now + timedelta(hours=12),
    }
    fields.update(overrides)
    session = UserSession(**fields)
    db.add(session)
    db.commit()
    return session


def auth_headers(db: Session, user: User, session: UserSession | None = None) -> dict[str, str]:
    """Skip the login endpoint: open a session and mint an access token directly (fast)."""
    session = session or make_session(db, user)
    token = create_token(
        user_id=user.id,
        tenant_id=user.tenant_id,
        session_id=session.id,
        token_type="access",
        lifetime=timedelta(minutes=60),
    )
    return {"Authorization": f"Bearer {token}"}
