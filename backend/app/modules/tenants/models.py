"""A tenant is one builder company. Everything a builder owns hangs off `tenants.id`.

Company profile fields follow SRS FR-009 (onboarding) and FR-010 (tenant configuration).
"""

from enum import StrEnum

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.models import TimestampMixin, UUIDPrimaryKeyMixin, str_enum


class TenantStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"


class Tenant(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    status: Mapped[TenantStatus] = mapped_column(
        str_enum(TenantStatus, length=20), default=TenantStatus.ACTIVE
    )
    address: Mapped[str | None] = mapped_column(Text)
    contact_email: Mapped[str | None] = mapped_column(String(255))
    contact_phone: Mapped[str | None] = mapped_column(String(20))
    timezone: Mapped[str] = mapped_column(String(50), default="Asia/Kolkata")
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    logo_file_key: Mapped[str | None] = mapped_column(String(300))  # set by T-40
    plan_code: Mapped[str | None] = mapped_column(String(50))  # subscription plans arrive in R2
