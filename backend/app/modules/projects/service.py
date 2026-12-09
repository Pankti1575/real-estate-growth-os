"""Business logic for projects. REFERENCE MODULE - copy this shape.

Rules every service follows:
1. First argument `db`, second `ctx` (who is calling). Never import Request/Response here.
2. Tenant-owned rows are read only through `scoped()` / `get_scoped()`.
3. Raise errors from core/exceptions.py, never HTTPException.
4. Write the audit row, then commit once at the end of each write.
"""

import uuid
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.core.exceptions import BusinessRuleError, ConflictError
from app.core.pagination import Page, PageParams, build_page, paginate
from app.core.tenancy import get_scoped, scoped
from app.modules.audit import service as audit
from app.modules.projects.models import Project
from app.modules.projects.schemas import ProjectCreate, ProjectFilters, ProjectRead, ProjectUpdate

ENTITY = "project"


def _snapshot(project: Project) -> dict[str, Any]:
    return ProjectRead.model_validate(project).model_dump(
        mode="json", exclude={"created_at", "updated_at"}
    )


def _ensure_code_free(
    db: Session, ctx: AuthContext, code: str, exclude_id: uuid.UUID | None = None
) -> None:
    stmt = scoped(Project, ctx).where(Project.code == code)
    if exclude_id:
        stmt = stmt.where(Project.id != exclude_id)
    if db.scalar(select(stmt.exists())):
        raise ConflictError(f"Project code '{code}' is already used")


def list_projects(
    db: Session, ctx: AuthContext, filters: ProjectFilters, params: PageParams
) -> Page[ProjectRead]:
    stmt = scoped(Project, ctx)
    if not filters.include_archived:
        stmt = stmt.where(Project.is_archived.is_(False))
    if filters.search:
        term = f"%{filters.search.strip()}%"
        stmt = stmt.where(
            or_(Project.name.ilike(term), Project.code.ilike(term), Project.rera_number.ilike(term))
        )
    if filters.project_type:
        stmt = stmt.where(Project.project_type == filters.project_type)
    if filters.status:
        stmt = stmt.where(Project.status == filters.status)
    if filters.city:
        stmt = stmt.where(Project.city.ilike(filters.city.strip()))

    rows, total = paginate(db, stmt.order_by(Project.created_at.desc(), Project.id), params)
    return build_page([ProjectRead.model_validate(p) for p in rows], total, params)


def get_project(db: Session, ctx: AuthContext, project_id: uuid.UUID) -> Project:
    return get_scoped(db, Project, project_id, ctx, label="Project")


def create_project(db: Session, ctx: AuthContext, data: ProjectCreate) -> Project:
    _ensure_code_free(db, ctx, data.code)
    project = Project(**data.model_dump(), tenant_id=ctx.tenant_id, created_by_id=ctx.user_id)
    db.add(project)
    try:
        db.flush()
    except IntegrityError as exc:  # two requests raced past _ensure_code_free
        db.rollback()
        raise ConflictError(f"Project code '{data.code}' is already used") from exc

    audit.record(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        action="CREATE",
        entity_type=ENTITY,
        entity_id=project.id,
        changes=_snapshot(project),
    )
    db.commit()
    return project


def update_project(
    db: Session, ctx: AuthContext, project_id: uuid.UUID, data: ProjectUpdate
) -> Project:
    project = get_project(db, ctx, project_id)
    updates = data.model_dump(exclude_unset=True)  # only fields the client actually sent
    if not updates:
        return project
    if "code" in updates and updates["code"] != project.code:
        _ensure_code_free(db, ctx, updates["code"], exclude_id=project.id)

    before = _snapshot(project)
    for field, value in updates.items():
        setattr(project, field, value)
    if (
        project.launch_date
        and project.possession_date
        and project.possession_date < project.launch_date
    ):
        db.rollback()
        raise BusinessRuleError("possession_date cannot be before launch_date")

    changes = audit.diff(before, _snapshot(project))
    if changes:
        audit.record(
            db,
            tenant_id=ctx.tenant_id,
            actor_id=ctx.user_id,
            action="UPDATE",
            entity_type=ENTITY,
            entity_id=project.id,
            changes=changes,
        )
    db.commit()
    db.refresh(project)
    return project


def archive_project(db: Session, ctx: AuthContext, project_id: uuid.UUID) -> None:
    """Soft delete: hidden from lists, but leads and bookings that point at it stay valid."""
    project = get_project(db, ctx, project_id)
    if project.is_archived:
        return
    project.is_archived = True
    audit.record(
        db,
        tenant_id=ctx.tenant_id,
        actor_id=ctx.user_id,
        action="ARCHIVE",
        entity_type=ENTITY,
        entity_id=project.id,
        changes={"is_archived": {"from": False, "to": True}},
    )
    db.commit()
