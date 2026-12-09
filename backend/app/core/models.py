"""Column mixins shared by every model.

Rule: every table that holds a builder's data inherits `TenantMixin`. That column is what
keeps one builder from ever seeing another builder's data (see core/tenancy.py).
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column


def str_enum(enum_cls: type[StrEnum], length: int = 30) -> Enum:
    """Column type for a Python StrEnum, stored as plain VARCHAR.

    VARCHAR (not a Postgres ENUM type) means adding a new value never needs an
    `ALTER TYPE` migration; Pydantic and SQLAlchemy still reject unknown values.
    """
    return Enum(
        enum_cls,
        native_enum=False,
        length=length,
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
    )


class UUIDPrimaryKeyMixin:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class TenantMixin:
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
