"""Example background task. Copy this pattern for real jobs, e.g. followups/tasks.py.

Pattern:
- One `tasks.py` per module, registered in workers/celery_app.py (`include=[...]`).
- Open the DB with `session_scope()`; never share a session between tasks.
- Keep tasks idempotent: running one twice must not double-send or double-write.
"""

import logging

from sqlalchemy import func, select, text

from app.core.database import session_scope
from app.modules.tenants.models import Tenant, TenantStatus
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="health.heartbeat")
def heartbeat() -> dict[str, int]:
    """Runs every 5 minutes (see beat_schedule). Proves the worker, beat and DB all work."""
    with session_scope(system=True) as db:
        db.execute(text("SELECT 1"))
        active = db.scalar(
            select(func.count()).select_from(Tenant).where(Tenant.status == TenantStatus.ACTIVE)
        )
    logger.info("Worker heartbeat: %s active tenants", active)
    return {"active_tenants": active or 0}
