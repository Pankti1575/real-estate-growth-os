"""Project = one real estate development (a tower block, a plotted layout, a mall...).

REFERENCE MODULE: copy this module's shape (models / schemas / service / router / tests)
for every new module. Towers and units will hang off `projects.id`.

Status-like values are UPPER_SNAKE_CASE strings (SRS 2.4 naming conventions).
Mandatory fields follow SRS FR-013: name, location, RERA number, project type.
"""

import uuid
from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Boolean, Date, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.models import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin, str_enum


class ProjectType(StrEnum):
    RESIDENTIAL = "RESIDENTIAL"
    COMMERCIAL = "COMMERCIAL"
    PLOTTED = "PLOTTED"
    MIXED_USE = "MIXED_USE"


class ProjectStatus(StrEnum):
    UPCOMING = "UPCOMING"
    UNDER_CONSTRUCTION = "UNDER_CONSTRUCTION"
    READY_TO_MOVE = "READY_TO_MOVE"
    COMPLETED = "COMPLETED"


class Project(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "projects"
    __table_args__ = (UniqueConstraint("tenant_id", "code"),)

    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str] = mapped_column(String(30))  # short code used in unit numbers, reports
    project_type: Mapped[ProjectType] = mapped_column(str_enum(ProjectType))
    status: Mapped[ProjectStatus] = mapped_column(
        str_enum(ProjectStatus), default=ProjectStatus.UPCOMING
    )
    rera_number: Mapped[str] = mapped_column(String(60))
    description: Mapped[str | None] = mapped_column(Text)

    address_line: Mapped[str | None] = mapped_column(String(300))
    city: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(100))
    pincode: Mapped[str | None] = mapped_column(String(10))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    total_land_area_acres: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    amenities: Mapped[list[str]] = mapped_column(JSONB, default=list)
    launch_date: Mapped[date | None] = mapped_column(Date)
    possession_date: Mapped[date | None] = mapped_column(Date)

    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
