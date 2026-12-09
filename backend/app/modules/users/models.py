"""Users and roles.

- A tenant user has `tenant_id` set and one `role`.
- The agency's Super Admin has `tenant_id = NULL` and `is_super_admin = True`; it manages
  tenants through the /platform endpoints and cannot read a builder's CRM data
  (SRS ROLE-01). The database enforces this too: `roles` has row-level security.
- Emails are unique across the whole platform, so login needs no company picker.
- `users` itself has no row-level security (login must find a user before the tenant is
  known), so services filter `User.tenant_id` by hand. See users/service.py.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.models import TimestampMixin, UUIDPrimaryKeyMixin, str_enum
from app.modules.tenants.models import Tenant


class UserStatus(StrEnum):
    """SRS 5.4 user lifecycle."""

    INVITED = "INVITED"  # invitation sent, password not set yet (FR-004)
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"  # temporarily blocked, still listed
    INACTIVE = "INACTIVE"  # deactivated, hidden from active lists (FR-007)


class Role(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "roles"
    __table_args__ = (UniqueConstraint("tenant_id", "slug"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    slug: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(100))
    permissions: Mapped[list[str]] = mapped_column(JSONB, default=list)
    is_system: Mapped[bool] = mapped_column(Boolean, default=True)


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    role_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("roles.id", ondelete="SET NULL"))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100), default="")
    phone: Mapped[str | None] = mapped_column(String(20))
    hashed_password: Mapped[str | None] = mapped_column(String(255))  # NULL while INVITED
    status: Mapped[UserStatus] = mapped_column(
        str_enum(UserStatus, length=20), default=UserStatus.ACTIVE, index=True
    )
    is_super_admin: Mapped[bool] = mapped_column(Boolean, default=False)

    # SRS SEC-AUTH-004: 5 failed logins lock the account for 30 minutes
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_ip: Mapped[str | None] = mapped_column(String(45))

    role: Mapped[Role | None] = relationship(lazy="joined")
    tenant: Mapped[Tenant | None] = relationship(lazy="joined")

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()
