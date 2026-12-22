import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import require_roles
from app.core.database import get_db
from app.models.notification_system import ReminderStatus, ScheduledReminder
from app.models.user import User, UserRole
from app.schemas.notification_system import (
    DeliveryStatsOut,
    FailedDeliveryOut,
    HodNotificationDashboardOut,
    NotificationDeliveryOut,
    ReminderReconcileResultOut,
    ReminderStatusSummaryOut,
    ScheduledReminderOut,
)
from app.services.notification_dispatcher import NotificationDispatcher
from app.services.notification_service import NotificationService
from app.services.reminder_scheduler import ReminderSchedulerService

reminders_router = APIRouter(prefix="/reminders", tags=["Reminders"])
hod_notifications_router = APIRouter(
    prefix="/hod/notifications", tags=["HOD Notification Monitoring"]
)

reminder_service = ReminderSchedulerService()
notify_service = NotificationService()
dispatcher = NotificationDispatcher()


@reminders_router.get("", response_model=list[ScheduledReminderOut], status_code=status.HTTP_200_OK)
def list_reminders(
    target_date: date | None = Query(default=None),
    reminder_status: ReminderStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=200),
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> list[ScheduledReminderOut]:
    if current_user.role == UserRole.HOD:
        return reminder_service.list_reminders(
            db, target_date=target_date, status=reminder_status, limit=limit
        )
    stmt = select(ScheduledReminder).where(
        ScheduledReminder.recipient_user_id == current_user.id
    )
    if target_date is not None:
        stmt = stmt.where(ScheduledReminder.occurrence_date == target_date)
    if reminder_status is not None:
        stmt = stmt.where(ScheduledReminder.status == reminder_status)
    rows = list(
        db.scalars(stmt.order_by(ScheduledReminder.scheduled_for.asc()).limit(limit)).all()
    )
    return [ScheduledReminderOut.model_validate(r) for r in rows]


@reminders_router.get(
    "/status", response_model=ReminderStatusSummaryOut, status_code=status.HTTP_200_OK
)
def get_reminders_status(
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> ReminderStatusSummaryOut:
    return reminder_service.get_status_summary(db)


@reminders_router.post(
    "/reconcile", response_model=ReminderReconcileResultOut, status_code=status.HTTP_200_OK
)
def reconcile_reminders(
    target_date: date | None = Query(default=None),
    dispatch_due: bool = Query(default=True),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> ReminderReconcileResultOut:
    return reminder_service.reconcile_for_date(
        db, target_date=target_date, dispatch_due=dispatch_due
    )


@hod_notifications_router.get(
    "/delivery-stats", response_model=DeliveryStatsOut, status_code=status.HTTP_200_OK
)
def get_delivery_stats(
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> DeliveryStatsOut:
    return notify_service.get_hod_delivery_stats(db)


@hod_notifications_router.get(
    "/failed", response_model=list[FailedDeliveryOut], status_code=status.HTTP_200_OK
)
def list_failed_deliveries(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[FailedDeliveryOut]:
    return notify_service.list_failed_deliveries(db, limit=limit)


@hod_notifications_router.post(
    "/{delivery_id}/retry",
    response_model=NotificationDeliveryOut,
    status_code=status.HTTP_200_OK,
)
def retry_delivery(
    delivery_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> NotificationDeliveryOut:
    delivery = dispatcher.retry_single_delivery(db, delivery_id)
    return NotificationDeliveryOut.model_validate(delivery)


@hod_notifications_router.get(
    "/dashboard",
    response_model=HodNotificationDashboardOut,
    status_code=status.HTTP_200_OK,
)
def get_hod_notification_dashboard(
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodNotificationDashboardOut:
    summary = reminder_service.get_status_summary(db)
    return notify_service.get_hod_dashboard(db, summary)
