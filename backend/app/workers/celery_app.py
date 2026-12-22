from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "staffflow",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    timezone=settings.COLLEGE_TIMEZONE,
    enable_utc=True,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "reconcile-and-dispatch-reminders": {
            "task": "app.workers.tasks.reconcile_and_dispatch_reminders_task",
            "schedule": 30.0,
        },
        "process-notification-outbox": {
            "task": "app.workers.tasks.process_outbox_events_task",
            "schedule": 15.0,
        },
        "retry-failed-notification-deliveries": {
            "task": "app.workers.tasks.retry_failed_deliveries_task",
            "schedule": 60.0,
        },
        "cleanup-expired-notifications-daily": {
            "task": "app.workers.tasks.cleanup_expired_notifications_task",
            "schedule": 86400.0,
        },
    },
)
