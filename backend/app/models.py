"""Import every model here so SQLAlchemy and Alembic see the full schema.

When you add a module with a models.py, add one import line below. If you forget,
`alembic revision --autogenerate` will not see your tables.
"""

from app.modules.audit.models import AuditLog
from app.modules.auth.models import UserSession
from app.modules.projects.models import Project
from app.modules.tenants.models import Tenant
from app.modules.users.models import Role, User

__all__ = ["AuditLog", "Project", "Role", "Tenant", "User", "UserSession"]
