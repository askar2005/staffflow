import enum
import uuid
from datetime import date, datetime, time
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.department import Department
    from app.models.leave_sub import Notification
    from app.models.staff import Staff
    from app.models.timetable import Timetable, TimetableSession
    from app.models.user import User


class DeliveryChannel(str, enum.Enum):
    IN_APP = "IN_APP"
    WEBSOCKET = "WEBSOCKET"
    WEB_PUSH = "WEB_PUSH"
    FCM = "FCM"
    EMAIL = "EMAIL"


class DeliveryStatus(str, enum.Enum):
    PENDING = "PENDING"
    SENT = "SENT"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    DEAD_LETTER = "DEAD_LETTER"


class OutboxStatus(str, enum.Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"
    DEAD_LETTER = "DEAD_LETTER"


class ReminderStatus(str, enum.Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    SENT = "SENT"
    SKIPPED = "SKIPPED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class NotificationDelivery(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "notification_deliveries"
    __table_args__ = (
        UniqueConstraint("notification_id", "channel", name="uq_notification_delivery_channel"),
        Index("ix_notification_deliveries_status_retry", "status", "next_retry_at"),
    )

    notification_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("notifications.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    channel: Mapped[DeliveryChannel] = mapped_column(
        Enum(DeliveryChannel, name="delivery_channel_enum"),
        index=True,
        nullable=False,
    )
    status: Mapped[DeliveryStatus] = mapped_column(
        Enum(DeliveryStatus, name="delivery_status_enum"),
        default=DeliveryStatus.PENDING,
        index=True,
        nullable=False,
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(200), nullable=True)

    notification: Mapped["Notification"] = relationship()


class NotificationPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "notification_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    push_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    class_reminders_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    timetable_changes_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    substitute_alerts_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    leave_status_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    quiet_hours_start: Mapped[time | None] = mapped_column(Time, nullable=True)
    quiet_hours_end: Mapped[time | None] = mapped_column(Time, nullable=True)

    user: Mapped["User"] = relationship()


class InstitutionNotificationPolicy(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institution_notification_policies"

    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=True,
    )
    default_class_reminders_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    mandatory_timetable_alerts: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    mandatory_substitute_alerts: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    mandatory_leave_alerts: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reminder_lead_minutes: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    late_grace_minutes: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    retention_days: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    department: Mapped["Department | None"] = relationship()
    updated_by_user: Mapped["User | None"] = relationship()


class OutboxEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "notification_outbox_events"
    __table_args__ = (
        Index("ix_outbox_status_next_retry", "status", "next_retry_at"),
    )

    event_type: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    related_entity_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    related_entity_id: Mapped[uuid.UUID | None] = mapped_column(index=True, nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    status: Mapped[OutboxStatus] = mapped_column(
        Enum(OutboxStatus, name="outbox_status_enum"),
        default=OutboxStatus.PENDING,
        index=True,
        nullable=False,
    )
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class ScheduledReminder(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "scheduled_reminders"
    __table_args__ = (
        Index("ix_scheduled_reminders_status_for", "status", "scheduled_for"),
        Index("ix_scheduled_reminders_session_date", "timetable_session_id", "occurrence_date"),
    )

    timetable_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timetables.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    timetable_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timetable_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    occurrence_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    recipient_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    recipient_role: Mapped[str] = mapped_column(String(20), nullable=False)
    effective_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_substitute: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    class_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    status: Mapped[ReminderStatus] = mapped_column(
        Enum(ReminderStatus, name="reminder_status_enum"),
        default=ReminderStatus.PENDING,
        index=True,
        nullable=False,
    )
    skip_or_cancel_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(220), unique=True, nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notification_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("notifications.id", ondelete="SET NULL"),
        nullable=True,
    )

    timetable: Mapped["Timetable"] = relationship()
    timetable_session: Mapped["TimetableSession"] = relationship()
    recipient_user: Mapped["User"] = relationship()
    effective_staff: Mapped["Staff | None"] = relationship()
    notification: Mapped["Notification | None"] = relationship()


class PushSubscription(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "push_subscriptions"
    __table_args__ = (
        UniqueConstraint("user_id", "channel", "token_hash", name="uq_push_sub_user_channel_hash"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    channel: Mapped[DeliveryChannel] = mapped_column(
        Enum(DeliveryChannel, name="delivery_channel_enum", create_type=False),
        nullable=False,
    )
    endpoint_or_token: Mapped[str] = mapped_column(Text, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    p256dh_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    auth_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    device_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship()
