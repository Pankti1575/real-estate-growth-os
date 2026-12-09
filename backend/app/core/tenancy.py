"""Tenant scoping helpers - the main guard against one builder seeing another's data.

THE RULE: every query on a tenant-owned table starts from `scoped(Model, ctx)` or
`get_scoped(db, Model, id, ctx)`. Never write `select(Model)` for a TenantMixin model in a
service. A record from another tenant must look exactly like a record that does not exist
(404, not 403), so nobody can probe for other builders' IDs.

tests/test_tenant_isolation.py proves this for every module. Add your module to it.
"""

import uuid
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.core.exceptions import NotFoundError
from app.core.models import TenantMixin


def scoped[M: TenantMixin](model: type[M], ctx: AuthContext) -> Select[Any]:
    """`SELECT model ... WHERE model.tenant_id = <caller's tenant>`; add filters after it."""
    return select(model).where(model.tenant_id == ctx.tenant_id)


def get_scoped[M: TenantMixin](
    db: Session, model: type[M], obj_id: uuid.UUID, ctx: AuthContext, *, label: str | None = None
) -> M:
    """Load one row by id inside the caller's tenant, or raise NotFoundError."""
    obj = db.scalar(scoped(model, ctx).where(model.id == obj_id))  # type: ignore[attr-defined]
    if obj is None:
        raise NotFoundError(f"{label or model.__name__} not found")
    return obj
