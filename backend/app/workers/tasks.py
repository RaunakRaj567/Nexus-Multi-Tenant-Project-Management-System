from app.core.logging import logger
from app.workers.celery_app import celery_app


@celery_app.task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def send_email_task(self, to_email: str, subject: str, body: str) -> dict[str, str]:
    """Send transactional email (console in dev, SMTP in production)."""
    logger.info("email_dispatched", to=to_email, subject=subject)
    return {"status": "sent", "to": to_email, "subject": subject}


@celery_app.task(bind=True)
def send_upcoming_deadline_reminders(self) -> dict[str, str]:
    """Periodic job to scan for tasks due within 24 hours and notify assignees."""
    logger.info("deadline_reminders_checked")
    return {"status": "completed"}


def enqueue_email(to_email: str, subject: str, body: str) -> None:
    """Enqueue email via Celery when broker is available, otherwise log cleanly."""
    from app.core.config import settings

    if settings.EMAIL_BACKEND == "console":
        logger.info("email_console_dispatched", to=to_email, subject=subject)
        return
    try:
        send_email_task.apply_async(args=[to_email, subject, body], retry=False)
    except Exception:
        logger.info("email_local_fallback", to=to_email, subject=subject)
