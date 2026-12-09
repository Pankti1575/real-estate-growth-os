import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.validators import PersonName, StrongPassword
from app.modules.auth.schemas import RoleBrief
from app.modules.users.models import UserStatus


class RoleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    permissions: list[str]
    is_system: bool


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    first_name: str
    last_name: str
    full_name: str
    phone: str | None
    status: UserStatus
    role: RoleBrief | None
    locked_until: datetime | None
    last_login_at: datetime | None
    created_at: datetime


class UserCreate(BaseModel):
    email: EmailStr
    first_name: PersonName
    last_name: PersonName | None = ""
    phone: str | None = Field(None, max_length=20)
    password: StrongPassword
    role_slug: str = Field(examples=["sales_executive"])


class UserUpdate(BaseModel):
    """PATCH: send only the fields you want to change."""

    first_name: PersonName | None = None
    last_name: PersonName | None = None
    phone: str | None = Field(None, max_length=20)
    role_slug: str | None = None
    status: UserStatus | None = Field(None, description="ACTIVE, SUSPENDED or INACTIVE")


class UserFilters(BaseModel):
    search: str | None = Field(None, description="Matches name or email")
    role_slug: str | None = None
    status: UserStatus | None = None
