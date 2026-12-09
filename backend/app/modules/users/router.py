import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import AuthContext, DbSession, require
from app.core.pagination import Page, PageParams
from app.core.permissions import P
from app.modules.users import service
from app.modules.users.schemas import RoleRead, UserCreate, UserFilters, UserRead, UserUpdate

router = APIRouter(tags=["users"])

CanReadUsers = Annotated[AuthContext, Depends(require(P.USERS_READ))]
CanManageUsers = Annotated[AuthContext, Depends(require(P.USERS_MANAGE))]


@router.get("/roles", response_model=list[RoleRead])
def list_roles(db: DbSession, ctx: CanReadUsers) -> list[RoleRead]:
    return [RoleRead.model_validate(r) for r in service.list_roles(db, ctx)]


@router.get("/users", response_model=Page[UserRead])
def list_users(
    db: DbSession,
    ctx: CanReadUsers,
    filters: Annotated[UserFilters, Query()],
    page: Annotated[PageParams, Query()],
) -> Page[UserRead]:
    return service.list_users(db, ctx, filters, page)


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, db: DbSession, ctx: CanManageUsers) -> UserRead:
    return UserRead.model_validate(service.create_user(db, ctx, body))


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(
    user_id: uuid.UUID, body: UserUpdate, db: DbSession, ctx: CanManageUsers
) -> UserRead:
    return UserRead.model_validate(service.update_user(db, ctx, user_id, body))


@router.post("/users/{user_id}/unlock", response_model=UserRead)
def unlock_user(user_id: uuid.UUID, db: DbSession, ctx: CanManageUsers) -> UserRead:
    """Clear a lockout caused by 5 failed sign-in attempts."""
    return UserRead.model_validate(service.unlock_user(db, ctx, user_id))
