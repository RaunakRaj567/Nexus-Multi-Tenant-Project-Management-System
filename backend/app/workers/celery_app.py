from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "nexus",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    broker_connection_retry=False,
    broker_connection_max_retries=0,
    broker_transport_options={"socket_connect_timeout": 0.3, "socket_timeout": 0.3, "max_retries": 0},
    beat_schedule={
        "check-upcoming-task-deadlines": {
            "task": "app.workers.tasks.send_upcoming_deadline_reminders",
            "schedule": crontab(minute="0", hour="*/6"),
        }
    },
)
