import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.validators import PersonName, StrongPassword
from app.modules.tenants.models import TenantStatus


class TenantCreate(BaseModel):
    """Onboard a builder (SRS FR-009): the company, its default roles and its owner login."""

    name: str = Field(min_length=2, max_length=200, examples=["Shree Developers"])
    slug: str = Field(
        min_length=2, max_length=80, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", examples=["shree-dev"]
    )
    address: str | None = Field(None, max_length=1000)
    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(None, max_length=20)
    timezone: str = Field("Asia/Kolkata", max_length=50)
    currency: str = Field("INR", min_length=3, max_length=3)
    plan_code: str | None = Field(None, max_length=50, examples=["PILOT"])
    owner_first_name: PersonName
    owner_last_name: PersonName | None = None
    owner_email: EmailStr
    owner_password: StrongPassword


class TenantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    status: TenantStatus
    address: str | None
    contact_email: str | None
    contact_phone: str | None
    timezone: str
    currency: str
    plan_code: str | None
    created_at: datetime


class TenantStatusUpdate(BaseModel):
    status: TenantStatus
