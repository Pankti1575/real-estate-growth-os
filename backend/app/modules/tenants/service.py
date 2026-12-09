"""Platform (Super Admin) operations on builder companies (SRS FR-009).

The Super Admin's requests run with row-level security bypassed (see core/deps.py), which
is what lets onboarding create the new tenant's roles. Keep these functions to company-level
records: the Super Admin must not read a builder's CRM data (SRS ROLE-01).
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.pagination import Page, PageParams, build_page, paginate
from app.core.permissions import DEFAULT_ROLES
from app.core.security import hash_password
from app.modules.audit import service as audit
from app.modules.tenants.models import Tenant, TenantStatus
from app.modules.tenants.schemas import TenantCreate, TenantRead
from app.modules.users.models import Role, User, UserStatus


def create_default_roles(db: Session, tenant_id: uuid.UUID) -> dict[str, Role]:
    roles = {
        slug: Role(
            tenant_id=tenant_id,
            slug=slug,
            name=name,
            permissions=sorted(str(p) for p in permissions),
            is_system=True,
        )
        for slug, (name, permissions) in DEFAULT_ROLES.items()
    }
    db.add_all(roles.values())
    return roles


def create_tenant(db: Session, actor: User, data: TenantCreate) -> Tenant:
    if db.scalar(select(Tenant.id).where(Tenant.slug == data.slug)):
        raise ConflictError(f"A company with slug '{data.slug}' already exists")
    owner_email = data.owner_email.lower()
    if db.scalar(select(User.id).where(User.email == owner_email)):
        raise ConflictError(f"A user with email '{owner_email}' already exists")

    tenant = Tenant(
        name=data.name,
        slug=data.slug,
        address=data.address,
        contact_email=data.contact_email,
        contact_phone=data.contact_phone,
        timezone=data.timezone,
        currency=data.currency,
        plan_code=data.plan_code,
    )
    db.add(tenant)
    db.flush()  # assigns tenant.id

    roles = create_default_roles(db, tenant.id)
    db.flush()
    # T-38 replaces the password with an invitation email to the owner (FR-004, FR-009).
    db.add(
        User(
            tenant_id=tenant.id,
            role_id=roles["owner"].id,
            email=owner_email,
            first_name=data.owner_first_name,
            last_name=data.owner_last_name or "",
            hashed_password=hash_password(data.owner_password),
            status=UserStatus.ACTIVE,
        )
    )
    audit.record(
        db,
        tenant_id=tenant.id,
        actor_id=actor.id,
        action="CREATE",
        entity_type="tenant",
        entity_id=tenant.id,
        changes={"name": data.name, "slug": data.slug, "owner_email": owner_email},
    )
    db.commit()
    return tenant


def list_tenants(db: Session, params: PageParams) -> Page[TenantRead]:
    rows, total = paginate(db, select(Tenant).order_by(Tenant.created_at.desc()), params)
    return build_page([TenantRead.model_validate(t) for t in rows], total, params)


def set_status(db: Session, actor: User, tenant_id: uuid.UUID, status: TenantStatus) -> Tenant:
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise NotFoundError("Company not found")
    previous = tenant.status
    tenant.status = status
    audit.record(
        db,
        tenant_id=tenant.id,
        actor_id=actor.id,
        action="UPDATE",
        entity_type="tenant",
        entity_id=tenant.id,
        changes={"status": {"from": previous, "to": status}},
    )
    db.commit()
    return tenant
