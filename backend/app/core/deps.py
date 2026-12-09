"""FastAPI dependencies for auth, permissions and the DB session.

Use them in routers like this:

    @router.get("")
    def list_projects(
        db: DbSession,
        ctx: Annotated[AuthContext, Depends(require(P.PROJECTS_READ))],
    ): ...

`require(...)` guarantees: a valid access token tied to a live session, an ACTIVE user in an
ACTIVE tenant, and every listed permission. It also points the DB session at the caller's
tenant, so PostgreSQL row-level security applies to every query that follows.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import bypass_rls, get_db, set_tenant_context
from app.core.exceptions import AuthenticationError, PermissionDeniedError
from app.core.security import decode_token
from app.modules.auth.models import UserSession
from app.modules.tenants.models import TenantStatus
from app.modules.users.models import User, UserStatus

DbSession = Annotated[Session, Depends(get_db)]

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.api_v1_prefix}/auth/token")

# Refresh `last_activity_at` at most this often, so reads don't turn into a write each time.
_ACTIVITY_WRITE_INTERVAL = timedelta(seconds=60)


@dataclass(frozen=True)
class AuthContext:
    """Who is calling and what they may do. Passed from routers into services."""

    user: User
    tenant_id: uuid.UUID
    permissions: frozenset[str]

    @property
    def user_id(self) -> uuid.UUID:
        return self.user.id

    def has(self, permission: str) -> bool:
        return permission in self.permissions


def session_is_live(session: UserSession | None, now: datetime) -> bool:
    """SRS FR-005: not revoked, not past its absolute expiry, active in the last 30 minutes."""
    if session is None or session.revoked_at is not None or now >= session.expires_at:
        return False
    idle = timedelta(minutes=settings.session_idle_timeout_minutes)
    return now - session.last_activity_at <= idle


def get_current_user(
    db: DbSession, token: Annotated[str, Depends(oauth2_scheme)], request: Request
) -> User:
    try:
        payload = decode_token(token, "access")
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["sid"])
        tenant_id = uuid.UUID(payload["tid"]) if payload.get("tid") else None
    except (jwt.PyJWTError, ValueError) as exc:
        raise AuthenticationError("Invalid or expired token") from exc

    # Before the first query: scope this request to the token's tenant at database level.
    if tenant_id:
        set_tenant_context(db, tenant_id)
    else:
        bypass_rls(db)  # Super Admin: platform endpoints only, enforced by require()

    now = datetime.now(UTC)
    session = db.get(UserSession, session_id)
    if not session_is_live(session, now) or session.user_id != user_id:  # type: ignore[union-attr]
        raise AuthenticationError("Session expired, please sign in again")

    user = db.get(User, user_id)
    if user is None or user.status != UserStatus.ACTIVE or user.tenant_id != tenant_id:
        raise AuthenticationError("Invalid or expired token")
    if user.tenant is not None and user.tenant.status != TenantStatus.ACTIVE:
        raise PermissionDeniedError("This company account is suspended")

    if now - session.last_activity_at > _ACTIVITY_WRITE_INTERVAL:  # type: ignore[union-attr]
        session.last_activity_at = now  # type: ignore[union-attr]
        db.commit()

    request.state.user_id = str(user.id)
    request.state.tenant_id = str(tenant_id) if tenant_id else "platform"
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def _deny(db: Session, user: User, request: Request, reason: str, missing: list[str]) -> None:
    """SRS SEC-AC-010 / SEC-AUTHZ-008: every denied decision is audited."""
    from app.modules.audit import service as audit  # local import: audit imports core modules

    audit.record(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        action="ACCESS_DENIED",
        entity_type="endpoint",
        entity_id=f"{request.method} {request.url.path}"[:64],
        changes={"reason": reason, "missing": missing},
    )
    db.commit()


def require(*permissions: str) -> Callable[..., AuthContext]:
    """Dependency factory for tenant endpoints: checks every permission in `permissions`."""

    def dependency(user: CurrentUser, db: DbSession, request: Request) -> AuthContext:
        if user.tenant_id is None:
            _deny(db, user, request, "platform user on tenant endpoint", list(permissions))
            raise PermissionDeniedError("This endpoint is for company users only")
        granted = frozenset(user.role.permissions) if user.role else frozenset()
        missing = [p for p in permissions if p not in granted]
        if missing:
            _deny(db, user, request, "missing permission", missing)
            raise PermissionDeniedError("You do not have permission to do this", details=missing)
        request.state.granted = ",".join(permissions) or "authenticated"
        return AuthContext(user=user, tenant_id=user.tenant_id, permissions=granted)

    return dependency


def require_super_admin(user: CurrentUser, db: DbSession, request: Request) -> User:
    """Dependency for /platform endpoints (the agency's own admin panel)."""
    if not user.is_super_admin:
        _deny(db, user, request, "not a Super Admin", ["platform"])
        raise PermissionDeniedError("Super Admin only")
    request.state.granted = "platform"
    return user


SuperAdmin = Annotated[User, Depends(require_super_admin)]
