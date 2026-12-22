import uuid
from datetime import date, datetime, time
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.leave_sub import NotificationType
from app.models.notification_system import (
    DeliveryChannel,
    DeliveryStatus,
    ReminderStatus,
)


class NotificationDeliveryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    notification_id: uuid.UUID
    channel: DeliveryChannel
    status: DeliveryStatus
    attempt_count: int
    max_attempts: int
    last_attempt_at: datetime | None
    next_retry_at: datetime | None
    delivered_at: datetime | None
    failure_reason: str | None
    created_at: datetime


class NotificationDetailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recipient_user_id: uuid.UUID
    title: str
    message: str
    notification_type: NotificationType
    category: str
    priority: str
    related_entity_type: str | None
    related_entity_id: uuid.UUID | None
    related_leave_id: uuid.UUID | None
    related_session_id: uuid.UUID | None
    action_url: str | None
    is_read: bool
    read_at: datetime | None
    extra_data: dict[str, Any] | None
    created_at: datetime
    deliveries: list[NotificationDeliveryOut] = Field(default_factory=list)


class NotificationPageOut(BaseModel):
    items: list[NotificationDetailOut]
    total: int
    unread_count: int
    limit: int
    offset: int


class ChannelCapabilitiesOut(BaseModel):
    in_app: bool = True
    websocket: bool = True
    web_push: bool = False
    fcm: bool = False
    email: bool = False
    vapid_public_key: str | None = None
    college_timezone: str = "Asia/Kolkata"


class NotificationPreferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    in_app_enabled: bool
    push_enabled: bool
    email_enabled: bool
    class_reminders_enabled: bool
    timetable_changes_enabled: bool
    substitute_alerts_enabled: bool
    leave_status_enabled: bool
    quiet_hours_start: time | None
    quiet_hours_end: time | None
    capabilities: ChannelCapabilitiesOut | None = None
    mandatory_alerts: dict[str, bool] = Field(default_factory=dict)


class NotificationPreferenceUpdate(BaseModel):
    in_app_enabled: bool | None = None
    push_enabled: bool | None = None
    email_enabled: bool | None = None
    class_reminders_enabled: bool | None = None
    timetable_changes_enabled: bool | None = None
    substitute_alerts_enabled: bool | None = None
    leave_status_enabled: bool | None = None
    quiet_hours_start: time | None = None
    quiet_hours_end: time | None = None


class InstitutionNotificationPolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    department_id: uuid.UUID | None
    default_class_reminders_enabled: bool
    mandatory_timetable_alerts: bool
    mandatory_substitute_alerts: bool
    mandatory_leave_alerts: bool
    reminder_lead_minutes: int
    late_grace_minutes: int
    retention_days: int
    updated_at: datetime


class InstitutionNotificationPolicyUpdate(BaseModel):
    default_class_reminders_enabled: bool | None = None
    mandatory_timetable_alerts: bool | None = None
    mandatory_substitute_alerts: bool | None = None
    mandatory_leave_alerts: bool | None = None
    reminder_lead_minutes: int | None = Field(default=None, ge=1, le=30)
    late_grace_minutes: int | None = Field(default=None, ge=0, le=15)
    retention_days: int | None = Field(default=None, ge=7, le=365)


class PushSubscriptionCreate(BaseModel):
    channel: DeliveryChannel = DeliveryChannel.WEB_PUSH
    endpoint_or_token: str = Field(..., min_length=10, max_length=2000)
    p256dh_key: str | None = Field(default=None, max_length=255)
    auth_key: str | None = Field(default=None, max_length=255)
    device_label: str | None = Field(default=None, max_length=120)


class PushSubscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    channel: DeliveryChannel
    device_label: str | None
    is_active: bool
    last_used_at: datetime | None
    created_at: datetime


class PushUnsubscribeRequest(BaseModel):
    endpoint_or_token: str = Field(..., min_length=1)


class ScheduledReminderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    timetable_id: uuid.UUID
    timetable_session_id: uuid.UUID
    occurrence_date: date
    recipient_user_id: uuid.UUID
    recipient_role: str
    effective_staff_id: uuid.UUID | None
    is_substitute: bool
    class_start_at: datetime
    scheduled_for: datetime
    status: ReminderStatus
    skip_or_cancel_reason: str | None
    attempt_count: int
    sent_at: datetime | None
    notification_id: uuid.UUID | None


class ReminderStatusSummaryOut(BaseModel):
    college_timezone: str
    lead_minutes: int
    late_grace_minutes: int
    pending_count: int
    sent_count: int
    skipped_count: int
    cancelled_count: int
    failed_count: int
    embedded_scheduler_enabled: bool
    celery_configured: bool
    redis_reachable: bool


class ReminderReconcileResultOut(BaseModel):
    target_date: date
    scheduled_created: int
    cancelled_obsolete: int
    dispatched_now: int
    skipped_late: int


class DeliveryStatsOut(BaseModel):
    total_notifications: int
    unread_notifications: int
    deliveries_by_status: dict[str, int]
    deliveries_by_channel: dict[str, int]
    reminders_by_status: dict[str, int]
    outbox_by_status: dict[str, int]
    capabilities: ChannelCapabilitiesOut


class FailedDeliveryOut(BaseModel):
    delivery_id: uuid.UUID
    notification_id: uuid.UUID
    recipient_user_id: uuid.UUID
    notification_title: str
    notification_type: NotificationType
    channel: DeliveryChannel
    status: DeliveryStatus
    attempt_count: int
    max_attempts: int
    last_attempt_at: datetime | None
    next_retry_at: datetime | None
    failure_reason: str | None


class HodNotificationDashboardOut(BaseModel):
    stats: DeliveryStatsOut
    reminder_summary: ReminderStatusSummaryOut
    recent_alerts: list[NotificationDetailOut]
    failed_deliveries: list[FailedDeliveryOut]
    upcoming_reminders: list[ScheduledReminderOut]
