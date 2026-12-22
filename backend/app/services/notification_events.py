import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.notification_system import OutboxEvent, OutboxStatus
from app.models.timetable import Timetable
from app.services.timetable_change_detector import TimetableChangeDetector

logger = logging.getLogger("staffflow.outbox")


class NotificationOutboxService:
    """Transactional outbox for reliable event-driven notification generation and retries."""

    def enqueue_event(
        self,
        db: Session,
        *,
        event_type: str,
        payload: dict[str, Any],
        idempotency_key: str,
        related_entity_type: str | None = None,
        related_entity_id: uuid.UUID | None = None,
    ) -> OutboxEvent:
        existing = db.scalar(
            select(OutboxEvent).where(OutboxEvent.idempotency_key == idempotency_key)
        )
        if existing is not None:
            return existing
        ev = OutboxEvent(
            event_type=event_type,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            payload=payload,
            idempotency_key=idempotency_key[:200],
            status=OutboxStatus.PENDING,
            retry_count=0,
            max_retries=5,
        )
        db.add(ev)
        db.flush()
        return ev

    def process_event(self, db: Session, ev: OutboxEvent) -> None:
        if ev.event_type == "TIMETABLE_PUBLISHED":
            tt_id = uuid.UUID(ev.payload["timetable_id"])
            archived_ids = [uuid.UUID(x) for x in ev.payload.get("archived_previous_ids", [])]
            actor_id = (
                uuid.UUID(ev.payload["actor_user_id"])
                if ev.payload.get("actor_user_id")
                else None
            )
            tt = db.get(Timetable, tt_id)
            if tt is not None:
                detector = TimetableChangeDetector()
                detector.handle_timetable_published(db, tt, archived_ids, actor_id)
        else:
            logger.debug("Outbox event %s acknowledged (type=%s)", ev.id, ev.event_type)

    def process_pending_events(self, db: Session, limit: int = 50) -> int:
        now = datetime.now(timezone.utc)
        stmt = (
            select(OutboxEvent)
            .where(
                OutboxEvent.status.in_([OutboxStatus.PENDING, OutboxStatus.FAILED]),
            )
            .order_by(OutboxEvent.created_at.asc())
            .limit(limit)
        )
        try:
            stmt = stmt.with_for_update(skip_locked=True)
        except Exception:
            pass

        events = list(db.scalars(stmt).all())
        processed = 0
        for ev in events:
            if ev.next_retry_at is not None and ev.next_retry_at > now:
                continue
            ev.status = OutboxStatus.PROCESSING
            db.flush()
            try:
                self.process_event(db, ev)
                ev.status = OutboxStatus.PROCESSED
                ev.processed_at = datetime.now(timezone.utc)
                ev.error_message = None
                processed += 1
            except Exception as exc:
                logger.warning("Outbox processing failed for %s: %s", ev.id, exc)
                ev.retry_count += 1
                ev.error_message = str(exc)[:1000]
                if ev.retry_count >= ev.max_retries:
                    ev.status = OutboxStatus.DEAD_LETTER
                    ev.next_retry_at = None
                else:
                    backoff = 15 * (2 ** (ev.retry_count - 1))
                    ev.status = OutboxStatus.FAILED
                    ev.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=backoff)
        if events:
            db.commit()
        return processed
