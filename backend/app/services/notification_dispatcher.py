import logging
import smtplib
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.models.leave_sub import Notification
from app.models.notification_system import (
    DeliveryChannel,
    DeliveryStatus,
    NotificationDelivery,
    PushSubscription,
)
from app.models.user import User
from app.services.notification_preferences import NotificationPreferenceService
from app.services.websocket_manager import ws_manager

logger = logging.getLogger("staffflow.dispatcher")


class NotificationDispatcher:
    """Delivers persisted notifications across IN_APP, WEBSOCKET, and configured external channels."""

    def __init__(self) -> None:
        self.pref_svc = NotificationPreferenceService()

    def _get_or_create_delivery(
        self, db: Session, notification_id: uuid.UUID, channel: DeliveryChannel
    ) -> NotificationDelivery:
        existing = db.scalar(
            select(NotificationDelivery).where(
                NotificationDelivery.notification_id == notification_id,
                NotificationDelivery.channel == channel,
            )
        )
        if existing is not None:
            return existing
        delivery = NotificationDelivery(
            notification_id=notification_id,
            channel=channel,
            status=DeliveryStatus.PENDING,
            attempt_count=0,
            max_attempts=4,
        )
        db.add(delivery)
        db.flush()
        return delivery

    def _serialize_ws_payload(self, note: Notification) -> dict[str, Any]:
        return {
            "event": "notification.created",
            "notification": {
                "id": str(note.id),
                "recipient_user_id": str(note.recipient_user_id),
                "title": note.title,
                "message": note.message,
                "notification_type": note.notification_type.value,
                "category": note.category,
                "priority": note.priority,
                "related_entity_type": note.related_entity_type,
                "related_entity_id": str(note.related_entity_id) if note.related_entity_id else None,
                "related_leave_id": str(note.related_leave_id) if note.related_leave_id else None,
                "related_session_id": str(note.related_session_id) if note.related_session_id else None,
                "action_url": note.action_url,
                "is_read": note.is_read,
                "created_at": note.created_at.isoformat() if note.created_at else datetime.now(timezone.utc).isoformat(),
            },
        }

    def dispatch_notification(self, db: Session, note: Notification) -> list[NotificationDelivery]:
        """Record delivery attempts for a persisted notification. Never deletes the notification on failure."""
        now = datetime.now(timezone.utc)
        deliveries: list[NotificationDelivery] = []

        # 1. IN_APP channel (already persisted in DB)
        in_app_allowed, skip_reason = self.pref_svc.should_deliver(
            db, note.recipient_user_id, note.notification_type, DeliveryChannel.IN_APP
        )
        d_in_app = self._get_or_create_delivery(db, note.id, DeliveryChannel.IN_APP)
        d_in_app.attempt_count += 1
        d_in_app.last_attempt_at = now
        if in_app_allowed:
            d_in_app.status = DeliveryStatus.DELIVERED
            d_in_app.delivered_at = now
        else:
            d_in_app.status = DeliveryStatus.SKIPPED
            d_in_app.failure_reason = skip_reason
        deliveries.append(d_in_app)

        # 2. WEBSOCKET real-time push
        if in_app_allowed:
            d_ws = self._get_or_create_delivery(db, note.id, DeliveryChannel.WEBSOCKET)
            d_ws.attempt_count += 1
            d_ws.last_attempt_at = now
            pushed = ws_manager.push_sync(note.recipient_user_id, self._serialize_ws_payload(note))
            if pushed:
                d_ws.status = DeliveryStatus.DELIVERED
                d_ws.delivered_at = now
            else:
                d_ws.status = DeliveryStatus.SKIPPED
                d_ws.failure_reason = "No active WebSocket connection; persisted for reconnect sync"
            deliveries.append(d_ws)

        # 3. Optional external channels (only if explicitly configured on server)
        caps = self.pref_svc.get_channel_capabilities()

        if caps.fcm:
            has_fcm = db.scalar(
                select(PushSubscription.id).where(
                    PushSubscription.user_id == note.recipient_user_id,
                    PushSubscription.channel == DeliveryChannel.FCM,
                    PushSubscription.is_active.is_(True),
                )
            )
            if has_fcm:
                d_fcm = self._get_or_create_delivery(db, note.id, DeliveryChannel.FCM)
                self._attempt_channel(db, note, d_fcm)
                deliveries.append(d_fcm)

        if caps.web_push:
            has_wp = db.scalar(
                select(PushSubscription.id).where(
                    PushSubscription.user_id == note.recipient_user_id,
                    PushSubscription.channel == DeliveryChannel.WEB_PUSH,
                    PushSubscription.is_active.is_(True),
                )
            )
            if has_wp:
                d_wp = self._get_or_create_delivery(db, note.id, DeliveryChannel.WEB_PUSH)
                self._attempt_channel(db, note, d_wp)
                deliveries.append(d_wp)

        if caps.email:
            allowed_email, _ = self.pref_svc.should_deliver(
                db, note.recipient_user_id, note.notification_type, DeliveryChannel.EMAIL
            )
            if allowed_email:
                d_email = self._get_or_create_delivery(db, note.id, DeliveryChannel.EMAIL)
                self._attempt_channel(db, note, d_email)
                deliveries.append(d_email)

        db.flush()
        return deliveries

    def _attempt_channel(
        self, db: Session, note: Notification, delivery: NotificationDelivery
    ) -> None:
        now = datetime.now(timezone.utc)
        allowed, skip_reason = self.pref_svc.should_deliver(
            db, note.recipient_user_id, note.notification_type, delivery.channel
        )
        if not allowed:
            delivery.status = DeliveryStatus.SKIPPED
            delivery.failure_reason = skip_reason
            delivery.last_attempt_at = now
            return

        delivery.attempt_count += 1
        delivery.last_attempt_at = now
        try:
            if delivery.channel == DeliveryChannel.EMAIL:
                msg_id = self._send_email(db, note)
            elif delivery.channel == DeliveryChannel.FCM:
                msg_id = self._send_fcm(db, note)
            elif delivery.channel == DeliveryChannel.WEB_PUSH:
                msg_id = self._send_web_push(db, note)
            else:
                msg_id = None

            delivery.status = DeliveryStatus.DELIVERED
            delivery.delivered_at = now
            delivery.next_retry_at = None
            delivery.failure_reason = None
            delivery.provider_message_id = msg_id
        except Exception as exc:
            logger.warning(
                "Delivery failed notification_id=%s channel=%s attempt=%d: %s",
                note.id,
                delivery.channel.value,
                delivery.attempt_count,
                exc,
            )
            delivery.failure_reason = str(exc)[:480]
            if delivery.attempt_count >= delivery.max_attempts:
                delivery.status = DeliveryStatus.DEAD_LETTER
                delivery.next_retry_at = None
            else:
                backoff_seconds = 30 * (2 ** (delivery.attempt_count - 1))
                delivery.status = DeliveryStatus.FAILED
                delivery.next_retry_at = now + timedelta(seconds=backoff_seconds)

    def _send_email(self, db: Session, note: Notification) -> str | None:
        settings = get_settings()
        if not settings.SMTP_HOST or not settings.SMTP_FROM_EMAIL:
            raise RuntimeError("SMTP is not configured on server.")
        user = db.get(User, note.recipient_user_id)
        if user is None or not user.email:
            raise RuntimeError("Recipient user has no email address.")

        msg = EmailMessage()
        msg["Subject"] = f"[StaffFlow] {note.title}"
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = user.email
        msg.set_content(f"{note.title}\n\n{note.message}\n")

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return f"smtp:{user.email}"

    def _send_fcm(self, db: Session, note: Notification) -> str | None:
        settings = get_settings()
        if not settings.FCM_SERVER_KEY:
            raise RuntimeError("FCM_SERVER_KEY is not configured.")
        subs = list(
            db.scalars(
                select(PushSubscription).where(
                    PushSubscription.user_id == note.recipient_user_id,
                    PushSubscription.channel == DeliveryChannel.FCM,
                    PushSubscription.is_active.is_(True),
                )
            ).all()
        )
        if not subs:
            raise RuntimeError("No active FCM tokens for recipient.")
        sent_ids: list[str] = []
        with httpx.Client(timeout=10.0) as client:
            for sub in subs:
                resp = client.post(
                    "https://fcm.googleapis.com/fcm/send",
                    headers={"Authorization": f"key={settings.FCM_SERVER_KEY}"},
                    json={
                        "to": sub.endpoint_or_token,
                        "notification": {"title": note.title, "body": note.message},
                        "data": {"action_url": note.action_url or ""},
                    },
                )
                resp.raise_for_status()
                sub.last_used_at = datetime.now(timezone.utc)
                sent_ids.append(str(sub.id))
        return f"fcm:{','.join(sent_ids)}"

    def _send_web_push(self, db: Session, note: Notification) -> str | None:
        settings = get_settings()
        if not settings.VAPID_PUBLIC_KEY or not settings.VAPID_PRIVATE_KEY:
            raise RuntimeError("VAPID keys are not configured for Web Push.")
        try:
            from pywebpush import webpush  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("pywebpush package is not installed on server.") from exc

        subs = list(
            db.scalars(
                select(PushSubscription).where(
                    PushSubscription.user_id == note.recipient_user_id,
                    PushSubscription.channel == DeliveryChannel.WEB_PUSH,
                    PushSubscription.is_active.is_(True),
                )
            ).all()
        )
        if not subs:
            raise RuntimeError("No active Web Push subscriptions for recipient.")
        import json

        for sub in subs:
            webpush(
                subscription_info={
                    "endpoint": sub.endpoint_or_token,
                    "keys": {"p256dh": sub.p256dh_key or "", "auth": sub.auth_key or ""},
                },
                data=json.dumps({"title": note.title, "body": note.message, "url": note.action_url}),
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_claims={"sub": settings.VAPID_CLAIMS_EMAIL or "mailto:admin@staffflow.edu"},
            )
            sub.last_used_at = datetime.now(timezone.utc)
        return f"webpush:{len(subs)}"

    def retry_due_deliveries(self, db: Session, limit: int = 50) -> int:
        now = datetime.now(timezone.utc)
        due = list(
            db.scalars(
                select(NotificationDelivery)
                .where(
                    NotificationDelivery.status == DeliveryStatus.FAILED,
                    NotificationDelivery.next_retry_at <= now,
                )
                .order_by(NotificationDelivery.next_retry_at.asc())
                .limit(limit)
            ).all()
        )
        retried = 0
        for delivery in due:
            note = db.get(Notification, delivery.notification_id)
            if note is None:
                continue
            self._attempt_channel(db, note, delivery)
            retried += 1
        if retried:
            db.commit()
        return retried

    def retry_single_delivery(self, db: Session, delivery_id: uuid.UUID) -> NotificationDelivery:
        delivery = db.get(NotificationDelivery, delivery_id)
        if delivery is None:
            raise NotFoundError("Notification delivery record not found.")
        note = db.get(Notification, delivery.notification_id)
        if note is None:
            raise NotFoundError("Parent notification not found.")
        if delivery.status == DeliveryStatus.DEAD_LETTER:
            delivery.max_attempts = delivery.attempt_count + 1
        self._attempt_channel(db, note, delivery)
        db.commit()
        db.refresh(delivery)
        return delivery
