"""Sign-in, sessions and lockout (SRS FR-001, FR-005, FR-007, FR-008, SEC-AUTH-001..010).

Every authentication event is audited with IP address and user agent: LOGIN, LOGIN_FAILED,
ACCOUNT_LOCKED, LOGOUT, LOGOUT_ALL, REFRESH_REUSED.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import bypass_rls
from app.core.deps import session_is_live
from app.core.exceptions import AccountLockedError, AuthenticationError, PermissionDeniedError
from app.core.request_context import client_ip_var, user_agent_var
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.modules.audit import service as audit
from app.modules.auth.models import UserSession
from app.modules.auth.schemas import MeRead, RoleBrief, TenantBrief
from app.modules.tenants.models import TenantStatus
from app.modules.users.models import User, UserStatus

INVALID_CREDENTIALS = "Invalid email or password"  # same text for every failure (FR-001)

# Verified against when the email is unknown, so a wrong email and a wrong password take the
# same time to answer (prevents discovering which emails exist).
_DUMMY_HASH = hash_password("Not-a-real-password-1")


@dataclass
class IssuedTokens:
    access_token: str
    access_ttl: int
    refresh_token: str
    refresh_ttl: int  # cookie max-age in seconds


def _audit(db: Session, user: User | None, action: str, **changes: object) -> None:
    audit.record(
        db,
        tenant_id=user.tenant_id if user else None,
        actor_id=user.id if user else None,
        action=action,
        entity_type="user",
        entity_id=user.id if user else None,
        changes=dict(changes),
    )


def _ensure_can_sign_in(user: User) -> None:
    if user.status == UserStatus.INVITED:
        raise AuthenticationError("Please activate your account from the invitation email")
    if user.status != UserStatus.ACTIVE:
        raise PermissionDeniedError("Account inactive.")
    if user.tenant is not None and user.tenant.status != TenantStatus.ACTIVE:
        raise PermissionDeniedError("This company account is suspended")


def authenticate(db: Session, email: str, password: str) -> User:
    bypass_rls(db)  # sign-in is system work: the tenant is unknown until the user is found
    now = datetime.now(UTC)
    normalized = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized))

    if user is None or user.hashed_password is None:
        verify_password(password, _DUMMY_HASH)
        _audit(db, user, "LOGIN_FAILED", reason="unknown email", email=normalized)
        db.commit()
        raise AuthenticationError(INVALID_CREDENTIALS)

    if user.locked_until and user.locked_until > now:
        _audit(db, user, "LOGIN_FAILED", reason="account locked")
        db.commit()
        raise AccountLockedError("Account locked. Contact admin.")

    if not verify_password(password, user.hashed_password):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.login_max_failed_attempts:
            user.locked_until = now + timedelta(minutes=settings.login_lockout_minutes)
            user.failed_login_attempts = 0
            _audit(db, user, "ACCOUNT_LOCKED", minutes=settings.login_lockout_minutes)
            db.commit()
            raise AccountLockedError("Account locked. Contact admin.")
        _audit(db, user, "LOGIN_FAILED", reason="wrong password")
        db.commit()
        raise AuthenticationError(INVALID_CREDENTIALS)

    try:
        _ensure_can_sign_in(user)
    except (AuthenticationError, PermissionDeniedError) as exc:
        _audit(db, user, "LOGIN_FAILED", reason=exc.message)
        db.commit()
        raise
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    user.last_login_ip = client_ip_var.get()
    return user


def start_session(db: Session, user: User, *, remember_me: bool) -> IssuedTokens:
    """New session row + tokens. A fresh session on every login (SEC-AUTH-008)."""
    now = datetime.now(UTC)
    lifetime = (
        timedelta(days=settings.refresh_token_expire_days)
        if remember_me
        else timedelta(hours=settings.session_max_hours)
    )
    session = UserSession(
        user_id=user.id,
        tenant_id=user.tenant_id,
        refresh_jti=uuid.uuid4().hex,
        remember_me=remember_me,
        last_activity_at=now,
        expires_at=now + lifetime,
        ip_address=client_ip_var.get(),
        user_agent=user_agent_var.get(),
    )
    db.add(session)
    db.flush()
    _audit(db, user, "LOGIN", session_id=str(session.id), remember_me=remember_me)
    db.commit()
    return _issue(user, session, now)


def _issue(user: User, session: UserSession, now: datetime) -> IssuedTokens:
    access_lifetime = timedelta(minutes=settings.access_token_expire_minutes)
    common = {"user_id": user.id, "tenant_id": user.tenant_id, "session_id": session.id}
    access = create_token(**common, token_type="access", lifetime=access_lifetime)
    refresh_lifetime = session.expires_at - now
    refresh = create_token(
        **common, token_type="refresh", lifetime=refresh_lifetime, jti=session.refresh_jti
    )
    return IssuedTokens(
        access_token=access,
        access_ttl=int(access_lifetime.total_seconds()),
        refresh_token=refresh,
        refresh_ttl=int(refresh_lifetime.total_seconds()),
    )


def _session_from_refresh(db: Session, refresh_token: str | None) -> UserSession:
    if not refresh_token:
        raise AuthenticationError("Not signed in")
    try:
        payload = decode_token(refresh_token, "refresh")
        session = db.get(UserSession, uuid.UUID(payload["sid"]))
    except (jwt.PyJWTError, ValueError) as exc:
        raise AuthenticationError("Session expired, please sign in again") from exc
    if session is None:
        raise AuthenticationError("Session expired, please sign in again")
    if session.refresh_jti != payload["jti"] and session.revoked_at is None:
        # An old refresh token was replayed: it may be stolen. End the whole session.
        session.revoked_at = datetime.now(UTC)
        session.revoke_reason = "refresh_reused"
        audit.record(
            db,
            tenant_id=session.tenant_id,
            actor_id=session.user_id,
            action="REFRESH_REUSED",
            entity_type="session",
            entity_id=session.id,
        )
        db.commit()
        raise AuthenticationError("Session expired, please sign in again")
    return session


def refresh_session(db: Session, refresh_token: str | None) -> tuple[User, IssuedTokens]:
    bypass_rls(db)  # the user's tenant is only known once the session is loaded
    session = _session_from_refresh(db, refresh_token)
    now = datetime.now(UTC)
    if not session_is_live(session, now):
        raise AuthenticationError("Session expired, please sign in again")
    user = db.get(User, session.user_id)
    if user is None:
        raise AuthenticationError("Session expired, please sign in again")
    _ensure_can_sign_in(user)
    session.refresh_jti = uuid.uuid4().hex  # rotate: the previous refresh token is now dead
    session.last_activity_at = now
    db.commit()
    return user, _issue(user, session, now)


def end_session(db: Session, refresh_token: str | None) -> None:
    """Logout (SEC-AUTH-007). Silent if the cookie is already gone or invalid."""
    bypass_rls(db)
    try:
        session = _session_from_refresh(db, refresh_token)
    except AuthenticationError:
        return
    if session.revoked_at is None:
        session.revoked_at = datetime.now(UTC)
        session.revoke_reason = "logout"
        user = db.get(User, session.user_id)
        _audit(db, user, "LOGOUT", session_id=str(session.id))
        db.commit()


def revoke_all_sessions(db: Session, user_id: uuid.UUID, reason: str) -> None:
    """End every session of a user: logout-all, deactivation, suspension, password change."""
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC), revoke_reason=reason)
    )


def sign_out_everywhere(db: Session, user: User) -> None:
    revoke_all_sessions(db, user.id, "logout_all")
    _audit(db, user, "LOGOUT_ALL")
    db.commit()


def build_me(user: User) -> MeRead:
    return MeRead(
        id=user.id,
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        full_name=user.full_name,
        phone=user.phone,
        is_super_admin=user.is_super_admin,
        tenant=TenantBrief.model_validate(user.tenant) if user.tenant else None,
        role=RoleBrief.model_validate(user.role) if user.role else None,
        permissions=sorted(user.role.permissions) if user.role else [],
    )
