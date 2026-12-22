import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.notification_dispatcher import NotificationDispatcher
from app.services.notification_events import NotificationOutboxService
from app.services.notification_service import NotificationService
from app.services.reminder_scheduler import ReminderSchedulerService
from app.workers.celery_app import celery_app

logger = logging.getLogger("staffflow.workers")


def run_scheduler_tick() -> dict[str, int]:
    """Single idempotent tick executed by Celery Beat or embedded FastAPI scheduler."""
    db = SessionLocal()
    try:
        tz = ZoneInfo(get_settings().COLLEGE_TIMEZONE)
        now_utc = datetime.now(timezone.utc)
        today_local = now_utc.astimezone(tz).date()

        outbox_processed = NotificationOutboxService().process_pending_events(db, limit=50)
        reconcile_res = ReminderSchedulerService().reconcile_for_date(
            db, today_local, now_utc=now_utc, dispatch_due=True
        )
        retried = NotificationDispatcher().retry_due_deliveries(db, limit=50)
        return {
            "outbox_processed": outbox_processed,
            "reminders_created": reconcile_res.scheduled_created,
            "reminders_dispatched": reconcile_res.dispatched_now,
            "reminders_skipped": reconcile_res.skipped_late,
            "deliveries_retried": retried,
        }
    finally:
        db.close()


@celery_app.task(bind=True, max_retries=3, default_retry_delay=10)
def reconcile_and_dispatch_reminders_task(self):
    try:
        db = SessionLocal()
        try:
            tz = ZoneInfo(get_settings().COLLEGE_TIMEZONE)
            now_utc = datetime.now(timezone.utc)
            res = ReminderSchedulerService().reconcile_for_date(
                db, now_utc.astimezone(tz).date(), now_utc=now_utc, dispatch_due=True
            )
            return res.model_dump(mode="json")
        finally:
            db.close()
    except Exception as exc:
        logger.exception("reconcile_and_dispatch_reminders_task failed: %s", exc)
        raise self.retry(exc=exc)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=10)
def process_outbox_events_task(self):
    try:
        db = SessionLocal()
        try:
            count = NotificationOutboxService().process_pending_events(db, limit=50)
            return {"processed": count}
        finally:
            db.close()
    except Exception as exc:
        logger.exception("process_outbox_events_task failed: %s", exc)
        raise self.retry(exc=exc)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=30)
def retry_failed_deliveries_task(self):
    try:
        db = SessionLocal()
        try:
            count = NotificationDispatcher().retry_due_deliveries(db, limit=50)
            return {"retried": count}
        finally:
            db.close()
    except Exception as exc:
        logger.exception("retry_failed_deliveries_task failed: %s", exc)
        raise self.retry(exc=exc)


@celery_app.task
def cleanup_expired_notifications_task():
    db = SessionLocal()
    try:
        deleted = NotificationService().cleanup_expired_notifications(db)
        return {"deleted": deleted}
    finally:
        db.close()
