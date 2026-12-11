"""Pydantic schemas = the API contract. Naming pattern used in every module:

- <Entity>Create   body of POST   (required fields required)
- <Entity>Update   body of PATCH  (every field optional; only sent fields change)
- <Entity>Read     response body  (built from the ORM object: from_attributes=True)
- <Entity>Filters  query params of the list endpoint
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from app.modules.projects.models import ProjectStatus, ProjectType


def _strip_upper(value: object) -> object:
    return value.strip().upper() if isinstance(value, str) else value


# Reusable field types. Users may type "sh-01"; it is stored as "SH-01".
ProjectCode = Annotated[
    str,
    BeforeValidator(_strip_upper),
    Field(
        min_length=2,
        max_length=30,
        pattern=r"^[A-Z0-9-]+$",
        description="Short unique code, e.g. SH-01",
        examples=["SH-01"],
    ),
]

# SRS FR-013: RERA number is mandatory. Formats differ by state (e.g. PR/GJ/AHMEDABAD/...,
# P51800012345), so only the character set and length are checked here.
ReraNumber = Annotated[
    str,
    BeforeValidator(_strip_upper),
    Field(
        min_length=5,
        max_length=60,
        pattern=r"^[A-Z0-9][A-Z0-9/\-. ]+$",
        examples=["PR/GJ/GANDHINAGAR/GANDHINAGAR/AUDA/RAA01234/010125"],
    ),
]

ProjectName = Annotated[str, Field(min_length=3, max_length=200, examples=["Shree Heights"])]


class _ProjectFields(BaseModel):
    name: ProjectName
    code: ProjectCode
    project_type: ProjectType
    status: ProjectStatus = ProjectStatus.UPCOMING
    rera_number: ReraNumber
    description: str | None = Field(None, max_length=5000)
    address_line: str | None = Field(None, max_length=300)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    pincode: str | None = Field(None, pattern=r"^\d{6}$")
    latitude: Decimal | None = Field(None, ge=-90, le=90, decimal_places=6)
    longitude: Decimal | None = Field(None, ge=-180, le=180, decimal_places=6)
    total_land_area_acres: Decimal | None = Field(None, ge=0, decimal_places=2)
    amenities: list[str] = Field(default_factory=list, max_length=100)
    launch_date: date | None = None
    possession_date: date | None = None


class ProjectCreate(_ProjectFields):
    @model_validator(mode="after")
    def _dates_in_order(self) -> "ProjectCreate":
        if self.launch_date and self.possession_date and self.possession_date < self.launch_date:
            raise ValueError("possession_date cannot be before launch_date")
        return self


class ProjectUpdate(BaseModel):
    name: ProjectName | None = None
    code: ProjectCode | None = None
    project_type: ProjectType | None = None
    status: ProjectStatus | None = None
    rera_number: ReraNumber | None = None
    description: str | None = Field(None, max_length=5000)
    address_line: str | None = Field(None, max_length=300)
    city: str | None = Field(None, min_length=2, max_length=100)
    state: str | None = Field(None, min_length=2, max_length=100)
    pincode: str | None = Field(None, pattern=r"^\d{6}$")
    latitude: Decimal | None = Field(None, ge=-90, le=90, decimal_places=6)
    longitude: Decimal | None = Field(None, ge=-180, le=180, decimal_places=6)
    total_land_area_acres: Decimal | None = Field(None, ge=0, decimal_places=2)
    amenities: list[str] | None = Field(None, max_length=100)
    launch_date: date | None = None
    possession_date: date | None = None


class ProjectRead(_ProjectFields):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class ProjectFilters(BaseModel):
    search: str | None = Field(None, description="Matches name, code or RERA number")
    project_type: ProjectType | None = None
    status: ProjectStatus | None = None
    city: str | None = None
    include_archived: bool = False
