import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.leave_sub import NotificationType
from app.models.notification_system import (
    DeliveryChannel,
    InstitutionNotificationPolicy,
    NotificationPreference,
)
from app.models.user import User
from app.schemas.notification_system import (
    ChannelCapabilitiesOut,
    InstitutionNotificationPolicyOut,
    InstitutionNotificationPolicyUpdate,
    NotificationPreferenceOut,
    NotificationPreferenceUpdate,
)

TIMETABLE_TYPES = {
    NotificationType.TIMETABLE_PUBLISHED,
    NotificationType.TIMETABLE_UPDATED,
    NotificationType.TIMETABLE_SESSION_CANCELLED,
    NotificationType.TIMETABLE_SESSION_RESTORED,
    NotificationType.SCHEDULE_UPDATED,
}
SUBSTITUTE_TYPES = {
    NotificationType.SUBSTITUTE_RECOMMENDED,
    NotificationType.SUBSTITUTE_ASSIGNED,
    NotificationType.SUBSTITUTE_CONFIRMED,
    NotificationType.SUBSTITUTE_CANCELLED,
    NotificationType.SUBSTITUTE_REPLACED,
    NotificationType.UNRESOLVED_SESSION,
}
LEAVE_TYPES = {
    NotificationType.LEAVE_SUBMITTED,
    NotificationType.LEAVE_APPROVED,
    NotificationType.LEAVE_REJECTED,
    NotificationType.LEAVE_CANCEL_REQUESTED,
    NotificationType.LEAVE_CANCELLED,
    NotificationType.LEAVE_CANCEL_REJECTED,
}


class NotificationPreferenceService:
    """Manages per-user notification preferences and institutional mandatory policies."""

    def get_channel_capabilities(self) -> ChannelCapabilitiesOut:
        settings = get_settings()
        web_push_ok = bool(settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY)
        fcm_ok = bool(settings.FCM_SERVER_KEY)
        email_ok = bool(settings.SMTP_HOST and settings.SMTP_FROM_EMAIL)
        return ChannelCapabilitiesOut(
            in_app=True,
            websocket=True,
            web_push=web_push_ok,
            fcm=fcm_ok,
            email=email_ok,
            vapid_public_key=settings.VAPID_PUBLIC_KEY if web_push_ok else None,
            college_timezone=settings.COLLEGE_TIMEZONE,
        )

    def get_or_create_institution_policy(
        self, db: Session, department_id: uuid.UUID | None = None
    ) -> InstitutionNotificationPolicy:
        policy = db.scalar(
            select(InstitutionNotificationPolicy).where(
                InstitutionNotificationPolicy.department_id == department_id
            )
        )
        if policy is None and department_id is not None:
            # Fallback to global policy if department-specific doesn't exist yet
            policy = db.scalar(
                select(InstitutionNotificationPolicy).where(
                    InstitutionNotificationPolicy.department_id.is_(None)
                )
            )
        if policy is None:
            settings = get_settings()
            policy = InstitutionNotificationPolicy(
                department_id=None,
                default_class_reminders_enabled=True,
                mandatory_timetable_alerts=True,
                mandatory_substitute_alerts=True,
                mandatory_leave_alerts=True,
                reminder_lead_minutes=settings.REMINDER_LEAD_MINUTES,
                late_grace_minutes=settings.REMINDER_LATE_GRACE_MINUTES,
                retention_days=settings.NOTIFICATION_RETENTION_DAYS,
            )
            db.add(policy)
            db.commit()
            db.refresh(policy)
        return policy

    def get_policy_out(
        self, db: Session, department_id: uuid.UUID | None = None
    ) -> InstitutionNotificationPolicyOut:
        return InstitutionNotificationPolicyOut.model_validate(
            self.get_or_create_institution_policy(db, department_id)
        )

    def update_institution_policy(
        self,
        db: Session,
        actor: User,
        payload: InstitutionNotificationPolicyUpdate,
        department_id: uuid.UUID | None = None,
    ) -> InstitutionNotificationPolicyOut:
        policy = db.scalar(
            select(InstitutionNotificationPolicy).where(
                InstitutionNotificationPolicy.department_id == department_id
            )
        )
        if policy is None:
            policy = self.get_or_create_institution_policy(db, None)
        for field, val in payload.model_dump(exclude_unset=True).items():
            setattr(policy, field, val)
        policy.updated_by_user_id = actor.id
        db.commit()
        db.refresh(policy)
        return InstitutionNotificationPolicyOut.model_validate(policy)

    def get_or_create_user_preferences(
        self, db: Session, user_id: uuid.UUID
    ) -> NotificationPreference:
        pref = db.scalar(
            select(NotificationPreference).where(NotificationPreference.user_id == user_id)
        )
        if pref is None:
            policy = self.get_or_create_institution_policy(db)
            pref = NotificationPreference(
                user_id=user_id,
                in_app_enabled=True,
                push_enabled=True,
                email_enabled=False,
                class_reminders_enabled=policy.default_class_reminders_enabled,
                timetable_changes_enabled=True,
                substitute_alerts_enabled=True,
                leave_status_enabled=True,
            )
            db.add(pref)
            db.commit()
            db.refresh(pref)
        return pref

    def get_user_preferences_out(
        self, db: Session, user_id: uuid.UUID
    ) -> NotificationPreferenceOut:
        pref = self.get_or_create_user_preferences(db, user_id)
        policy = self.get_or_create_institution_policy(db)
        out = NotificationPreferenceOut.model_validate(pref)
        out.capabilities = self.get_channel_capabilities()
        out.mandatory_alerts = {
            "timetable_changes": policy.mandatory_timetable_alerts,
            "substitute_alerts": policy.mandatory_substitute_alerts,
            "leave_status": policy.mandatory_leave_alerts,
        }
        return out

    def update_user_preferences(
        self,
        db: Session,
        user_id: uuid.UUID,
        payload: NotificationPreferenceUpdate,
    ) -> NotificationPreferenceOut:
        pref = self.get_or_create_user_preferences(db, user_id)
        for field, val in payload.model_dump(exclude_unset=True).items():
            setattr(pref, field, val)
        db.commit()
        db.refresh(pref)
        return self.get_user_preferences_out(db, user_id)

    def is_mandatory_notification(
        self, db: Session, notification_type: NotificationType
    ) -> bool:
        policy = self.get_or_create_institution_policy(db)
        if notification_type in TIMETABLE_TYPES and policy.mandatory_timetable_alerts:
            return True
        if notification_type in SUBSTITUTE_TYPES and policy.mandatory_substitute_alerts:
            return True
        if notification_type in LEAVE_TYPES and policy.mandatory_leave_alerts:
            return True
        return False

    def is_in_quiet_hours(self, pref: NotificationPreference) -> bool:
        if pref.quiet_hours_start is None or pref.quiet_hours_end is None:
            return False
        tz = ZoneInfo(get_settings().COLLEGE_TIMEZONE)
        now_t = datetime.now(tz).time()
        start, end = pref.quiet_hours_start, pref.quiet_hours_end
        if start <= end:
            return start <= now_t <= end
        return now_t >= start or now_t <= end

    def should_deliver(
        self,
        db: Session,
        user_id: uuid.UUID,
        notification_type: NotificationType,
        channel: DeliveryChannel,
    ) -> tuple[bool, str | None]:
        """Returns (allowed, skip_reason)."""
        pref = self.get_or_create_user_preferences(db, user_id)
        mandatory = self.is_mandatory_notification(db, notification_type)

        # Mandatory institutional alerts always deliver in-app
        if channel == DeliveryChannel.IN_APP:
            if mandatory:
                return True, None
            if not pref.in_app_enabled:
                return False, "In-app disabled by user preference"

        if not mandatory:
            if notification_type == NotificationType.CLASS_REMINDER and not pref.class_reminders_enabled:
                return False, "Class reminders disabled by user preference"
            if notification_type in TIMETABLE_TYPES and not pref.timetable_changes_enabled:
                return False, "Timetable alerts disabled by user preference"
            if notification_type in SUBSTITUTE_TYPES and not pref.substitute_alerts_enabled:
                return False, "Substitute alerts disabled by user preference"
            if notification_type in LEAVE_TYPES and not pref.leave_status_enabled:
                return False, "Leave status alerts disabled by user preference"

        if channel in (DeliveryChannel.WEB_PUSH, DeliveryChannel.FCM) and not pref.push_enabled:
            return False, "Push notifications disabled by user preference"
        if channel == DeliveryChannel.EMAIL and not pref.email_enabled:
            return False, "Email notifications disabled by user preference"

        if not mandatory and channel != DeliveryChannel.IN_APP and self.is_in_quiet_hours(pref):
            return False, "Suppressed during user quiet hours"

        return True, None
