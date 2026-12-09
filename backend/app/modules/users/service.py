"""Team management inside one builder company (SRS 5.4 user lifecycle, FR-007).

`users.tenant_id` is nullable (Super Admin has none) and `users` has no row-level security,
so User is not a TenantMixin model and cannot use `scoped()`. Every query here filters on
`User.tenant_id == ctx.tenant_id` by hand.
"""

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.core.pagination import Page, PageParams, build_page, paginate
from app.core.security import hash_password
from app.modules.audit import service as audit
from app.modules.auth.service import revoke_all_sessions
from app.modules.users.models import Role, User, UserStatus
from app.modules.users.schemas import UserCreate, UserFilters, UserRead, UserUpdate


def _role_by_slug(db: Session, ctx: AuthContext, slug: str) -> Role:
    role = db.scalar(select(Role).where(Role.tenant_id == ctx.tenant_id, Role.slug == slug))
    if role is None:
        raise NotFoundError(f"Role '{slug}' not found")
    return role


def _get_user(db: Session, ctx: AuthContext, user_id: uuid.UUID) -> User:
    user = db.scalar(select(User).where(User.id == user_id, User.tenant_id == ctx.tenant_id))
    if user is None:
        raise NotFoundError("User not found")
    return user


def list_roles(db: Session, ctx: AuthContext) -> list[Role]:
    return list(db.scalars(select(Role).where(Role.tenant_id == ctx.tenant_id).order_by(Role.name)))


def list_users(
    db: Session, ctx: AuthContext, filters: UserFilters, params: PageParams
) -> Page[UserRead]:
    stmt = select(User).where(User.tenant_id == ctx.tenant_id)
    if filters.search:
        term = f"%{filters.search.strip()}%"
        full_name = func.concat(User.first_name, " ", User.last_name)
        stmt = stmt.where(or_(full_name.ilike(term), User.email.ilike(term)))
    if filters.role_slug:
        stmt = stmt.join(Role, User.role_id == Role.id).where(Role.slug == filters.role_slug)
    if filters.status is not None:
        stmt = stmt.where(User.status == filters.status)
    rows, total = paginate(db, stmt.order_by(User.first_name, User.last_name, User.id), params)
    return build_page([UserRead.model_validate(u) for u in rows], total, params)


def create_user(db: Session, ctx: AuthContext, data: UserCreate) -> User:
    """Creates an ACTIVE user with a password set by the admin.
    T-38 replaces this with the invitation flow from SRS FR-004."""
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise ConflictError(f"A user with email '{email}' already exists")
    role = _role_by_slug(db, ctx, data.role_slug)
    user = User(
        tenant_id=ctx.tenant_id,
        role_id=role.id,
        email=email,
        first_name=data.first_name,
        last_name=data.last_name,
        phone=data.phone,
        hashed_password=hash_password(data.password),
        status=UserStatus.ACTIVE,
    )
    db.add(user)
    db.flush()
    audit.record(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        action="CREATE",
        entity_type="user",
        entity_id=user.id,
        changes={"email": email, "role": role.slug},
    )
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, ctx: AuthContext, user_id: uuid.UUID, data: UserUpdate) -> User:
    user = _get_user(db, ctx, user_id)
    changes: dict[str, object] = {}

    if data.status is not None and data.status != UserStatus.ACTIVE and user.id == ctx.user_id:
        raise BusinessRuleError("You cannot suspend or deactivate your own account")

    for field in ("first_name", "last_name", "phone"):
        value = getattr(data, field)
        if value is not None and value != getattr(user, field):
            changes[field] = {"from": getattr(user, field), "to": value}
            setattr(user, field, value)
    if data.role_slug is not None:
        role = _role_by_slug(db, ctx, data.role_slug)
        if role.id != user.role_id:
            changes["role"] = {"from": user.role.slug if user.role else None, "to": role.slug}
            user.role_id = role.id
    if data.status is not None and data.status != user.status:
        if user.status == UserStatus.INVITED:
            raise BusinessRuleError("An invited user becomes active by accepting the invitation")
        changes["status"] = {"from": user.status, "to": data.status}
        user.status = data.status
        if data.status != UserStatus.ACTIVE:
            # SRS FR-007 / SEC-AC-009: access ends immediately, not when tokens expire
            revoke_all_sessions(db, user.id, data.status.lower())

    if changes:
        audit.record(
            db,
            tenant_id=ctx.tenant_id,
            actor_id=ctx.user_id,
            action="UPDATE",
            entity_type="user",
            entity_id=user.id,
            changes=changes,
        )
        db.commit()
        db.refresh(user)
    return user


def unlock_user(db: Session, ctx: AuthContext, user_id: uuid.UUID) -> User:
    """Clear a lockout before its 30 minutes are up ("Account locked. Contact admin.")."""
    user = _get_user(db, ctx, user_id)
    user.locked_until = None
    user.failed_login_attempts = 0
    audit.record(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        action="UNLOCK",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    db.refresh(user)
    return user
