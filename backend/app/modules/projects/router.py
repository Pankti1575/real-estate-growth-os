"""HTTP layer for projects. REFERENCE MODULE - copy this shape.

Routers stay thin: declare the permission, parse input, call ONE service function, shape
the response. No queries and no business rules in here.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import AuthContext, DbSession, require
from app.core.pagination import Page, PageParams
from app.core.permissions import P
from app.modules.projects import service
from app.modules.projects.schemas import ProjectCreate, ProjectFilters, ProjectRead, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["projects"])

CanRead = Annotated[AuthContext, Depends(require(P.PROJECTS_READ))]
CanWrite = Annotated[AuthContext, Depends(require(P.PROJECTS_WRITE))]
CanDelete = Annotated[AuthContext, Depends(require(P.PROJECTS_DELETE))]


@router.get("", response_model=Page[ProjectRead])
def list_projects(
    db: DbSession,
    ctx: CanRead,
    filters: Annotated[ProjectFilters, Query()],
    page: Annotated[PageParams, Query()],
) -> Page[ProjectRead]:
    return service.list_projects(db, ctx, filters, page)


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectCreate, db: DbSession, ctx: CanWrite) -> ProjectRead:
    return ProjectRead.model_validate(service.create_project(db, ctx, body))


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: uuid.UUID, db: DbSession, ctx: CanRead) -> ProjectRead:
    return ProjectRead.model_validate(service.get_project(db, ctx, project_id))


@router.patch("/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: uuid.UUID, body: ProjectUpdate, db: DbSession, ctx: CanWrite
) -> ProjectRead:
    return ProjectRead.model_validate(service.update_project(db, ctx, project_id, body))


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_project(project_id: uuid.UUID, db: DbSession, ctx: CanDelete) -> None:
    service.archive_project(db, ctx, project_id)
