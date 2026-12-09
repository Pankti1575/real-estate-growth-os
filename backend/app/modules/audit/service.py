"""Write audit entries. Call `record()` inside the same transaction as the change itself,
BEFORE the service commits, so the change and its audit row are saved together or not at all.

The caller's IP address and user agent are added automatically from the current request
(set by core/middleware.py), so services never pass them by hand.
"""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.request_context import client_ip_var, user_agent_var
from app.modules.audit.models import AuditLog


def record(
    db: Session,
    *,
    tenant_id: uuid.UUID | None,
    actor_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | str | None,
    changes: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            changes=changes or {},
            ip_address=client_ip_var.get(),
            user_agent=user_agent_var.get(),
        )
    )


def diff(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """{"field": {"from": old, "to": new}} for every field whose value changed (AUD-003)."""
    return {
        key: {"from": before.get(key), "to": value}
        for key, value in after.items()
        if before.get(key) != value
    }
