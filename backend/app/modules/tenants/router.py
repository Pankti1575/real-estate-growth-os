"""Platform (agency) endpoints: onboard and suspend builder companies. Super Admin only."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.deps import DbSession, SuperAdmin
from app.core.pagination import Page, PageParams
from app.modules.tenants import service
from app.modules.tenants.schemas import TenantCreate, TenantRead, TenantStatusUpdate

router = APIRouter(prefix="/platform/tenants", tags=["platform: tenants"])


@router.get("", response_model=Page[TenantRead])
def list_tenants(
    db: DbSession, admin: SuperAdmin, page: Annotated[PageParams, Query()]
) -> Page[TenantRead]:
    return service.list_tenants(db, page)


@router.post("", response_model=TenantRead, status_code=status.HTTP_201_CREATED)
def create_tenant(body: TenantCreate, db: DbSession, admin: SuperAdmin) -> TenantRead:
    return TenantRead.model_validate(service.create_tenant(db, admin, body))


@router.patch("/{tenant_id}/status", response_model=TenantRead)
def set_tenant_status(
    tenant_id: uuid.UUID, body: TenantStatusUpdate, db: DbSession, admin: SuperAdmin
) -> TenantRead:
    return TenantRead.model_validate(service.set_status(db, admin, tenant_id, body.status))
