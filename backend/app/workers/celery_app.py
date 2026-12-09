"""Celery app: background jobs (imports, reminders, escalations, daily reports).

Run locally (Redis must be up):
    celery -A app.workers.celery_app worker --loglevel=info      # executes tasks
    celery -A app.workers.celery_app beat --loglevel=info        # triggers scheduled tasks

Adding a job: write it in `app/modules/<module>/tasks.py`, add that module path to
`include` below, and if it runs on a schedule add an entry to `beat_schedule`.
"""

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings
from app.core.logging import configure_logging

configure_logging()

celery_app = Celery(
    "growth_os",
    broker=settings.redis_url,
    include=[
        "app.modules.health.tasks",
    ],
)

celery_app.conf.update(
    timezone="Asia/Kolkata",  # schedules below are in IST; stored datetimes stay UTC
    enable_utc=True,
    task_acks_late=True,  # a task that crashes mid-way is retried, not lost
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=15 * 60,
    task_soft_time_limit=14 * 60,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "health-heartbeat": {
            "task": "health.heartbeat",
            "schedule": crontab(minute="*/5"),
        },
    },
)
