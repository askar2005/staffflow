import logging
import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.leave_sub import (
    LeaveAffectedSession,
    LeaveApplication,
    LeaveApplicationStatus,
    NotificationType,
    SubstituteAssignment,
    SubstituteAssignmentStatus,
)
from app.models.notification_system import ReminderStatus, ScheduledReminder
from app.models.schedule_config import PeriodConfiguration, WorkingDay
from app.models.section import Section
from app.models.staff import Staff
from app.models.student import Student
from app.models.timetable import (
    Timetable,
    TimetableSession,
    TimetableSessionSection,
    TimetableStatus,
)
from app.schemas.notification_system import (
    ReminderReconcileResultOut,
    ReminderStatusSummaryOut,
)
from app.services.notification_preferences import NotificationPreferenceService
from app.services.notification_service import NotificationService

logger = logging.getLogger("staffflow.reminders")


def _as_utc(dt: datetime) -> datetime:
    return (
        dt.replace(tzinfo=timezone.utc)
        if dt.tzinfo is None
        else dt.astimezone(timezone.utc)
    )


class ReminderSchedulerService:
    """Durable 5-minute class reminder scheduler using effective timetable & college timezone."""

    def __init__(self) -> None:
        self.notify = NotificationService()
        self.pref_svc = NotificationPreferenceService()

    def _college_tz(self) -> ZoneInfo:
        return ZoneInfo(get_settings().COLLEGE_TIMEZONE)

    def _get_period_start_time(
        self,
        db: Session,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID,
        day_of_week: int,
        period_number: int,
    ):
        wd = db.scalar(
            select(WorkingDay).where(
                WorkingDay.academic_year_id == academic_year_id,
                WorkingDay.semester_id == semester_id,
                WorkingDay.day_of_week == day_of_week,
                WorkingDay.is_working.is_(True),
            )
        )
        if wd is None:
            wd = db.scalar(
                select(WorkingDay).where(
                    WorkingDay.academic_year_id == academic_year_id,
                    WorkingDay.semester_id.is_(None),
                    WorkingDay.day_of_week == day_of_week,
                    WorkingDay.is_working.is_(True),
                )
            )
        if wd is None:
            return None
        pc = db.scalar(
            select(PeriodConfiguration).where(
                PeriodConfiguration.working_day_id == wd.id,
                PeriodConfiguration.period_number == period_number,
            )
        )
        return pc.start_time if pc else None

    def _get_students_for_sections(
        self, db: Session, section_ids: list[uuid.UUID]
    ) -> list[Student]:
        if not section_ids:
            return []
        sections = list(db.scalars(select(Section).where(Section.id.in_(section_ids))).all())
        seen_users: set[uuid.UUID] = set()
        result: list[Student] = []
        for sec in sections:
            matched = list(
                db.scalars(
                    select(Student).where(
                        Student.department_id == sec.department_id,
                        Student.academic_year_id == sec.academic_year_id,
                        Student.semester_id == sec.semester_id,
                        Student.current_year == sec.year_of_study,
                        Student.section == sec.name,
                        Student.is_active.is_(True),
                    )
                ).all()
            )
            for stu in matched:
                if stu.user_id not in seen_users:
                    seen_users.add(stu.user_id)
                    result.append(stu)
        return result

    def _resolve_effective_assignment(
        self, db: Session, session: TimetableSession, target_date: date
    ) -> tuple[Staff | None, bool, str | None]:
        """
        Returns (effective_staff, is_substitute, cancel_reason).
        If original faculty is on approved leave without a confirmed substitute, returns (None, False, reason).
        """
        confirmed_sub = db.scalar(
            select(SubstituteAssignment)
            .where(
                SubstituteAssignment.timetable_session_id == session.id,
                SubstituteAssignment.session_date == target_date,
                SubstituteAssignment.status == SubstituteAssignmentStatus.CONFIRMED,
            )
            .options(selectinload(SubstituteAssignment.substitute_staff))
        )
        if confirmed_sub and confirmed_sub.substitute_staff:
            return confirmed_sub.substitute_staff, True, None

        # Check if there is an approved leave affecting this session
        affected = db.scalar(
            select(LeaveAffectedSession)
            .join(LeaveApplication, LeaveAffectedSession.leave_application_id == LeaveApplication.id)
            .where(
                LeaveAffectedSession.timetable_session_id == session.id,
                LeaveAffectedSession.session_date == target_date,
                LeaveApplication.status == LeaveApplicationStatus.APPROVED,
            )
        )
        if affected is not None:
            return None, False, "Original faculty on approved leave with no confirmed substitute"

        return session.staff, False, None

    def reconcile_for_date(
        self,
        db: Session,
        target_date: date | None = None,
        *,
        now_utc: datetime | None = None,
        dispatch_due: bool = False,
    ) -> ReminderReconcileResultOut:
        tz = self._college_tz()
        now_utc = now_utc or datetime.now(timezone.utc)
        target_date = target_date or now_utc.astimezone(tz).date()
        day_of_week = target_date.isoweekday()  # 1=Mon .. 7=Sun

        policy = self.pref_svc.get_or_create_institution_policy(db)
        lead_minutes = policy.reminder_lead_minutes or get_settings().REMINDER_LEAD_MINUTES

        desired_by_key: dict[str, dict] = {}

        if 1 <= day_of_week <= 6:
            published_tts = list(
                db.scalars(
                    select(Timetable).where(Timetable.status == TimetableStatus.PUBLISHED)
                ).all()
            )
            for tt in published_tts:
                sessions = list(
                    db.scalars(
                        select(TimetableSession)
                        .where(
                            TimetableSession.timetable_id == tt.id,
                            TimetableSession.day_of_week == day_of_week,
                        )
                        .options(
                            selectinload(TimetableSession.staff),
                            selectinload(TimetableSession.subject),
                            selectinload(TimetableSession.room),
                            selectinload(TimetableSession.section_links).selectinload(
                                TimetableSessionSection.section
                            ),
                        )
                    ).all()
                )
                for sess in sessions:
                    start_t = self._get_period_start_time(
                        db,
                        tt.academic_year_id,
                        tt.semester_id,
                        day_of_week,
                        sess.start_period_number,
                    )
                    if start_t is None:
                        continue

                    local_start = datetime.combine(target_date, start_t, tzinfo=tz)
                    class_start_utc = local_start.astimezone(timezone.utc)
                    scheduled_for_utc = class_start_utc - timedelta(minutes=lead_minutes)

                    eff_staff, is_sub, _cancel_reason = self._resolve_effective_assignment(
                        db, sess, target_date
                    )
                    if eff_staff is None:
                        continue

                    # Faculty reminder (deduplicated once per logical session, even for combined labs!)
                    if eff_staff.user_id:
                        fac_key = f"rem:{sess.id}:{target_date.isoformat()}:FAC:{eff_staff.user_id}:{eff_staff.id}"
                        desired_by_key[fac_key] = {
                            "timetable_id": tt.id,
                            "timetable_session_id": sess.id,
                            "occurrence_date": target_date,
                            "recipient_user_id": eff_staff.user_id,
                            "recipient_role": "FACULTY",
                            "effective_staff_id": eff_staff.id,
                            "is_substitute": is_sub,
                            "class_start_at": class_start_utc,
                            "scheduled_for": scheduled_for_utc,
                        }

                    # Student reminders across all participating sections (deduplicated by user_id)
                    sec_ids = [link.section_id for link in sess.section_links]
                    for stu in self._get_students_for_sections(db, sec_ids):
                        stu_key = f"rem:{sess.id}:{target_date.isoformat()}:STU:{stu.user_id}:{eff_staff.id}"
                        desired_by_key[stu_key] = {
                            "timetable_id": tt.id,
                            "timetable_session_id": sess.id,
                            "occurrence_date": target_date,
                            "recipient_user_id": stu.user_id,
                            "recipient_role": "STUDENT",
                            "effective_staff_id": eff_staff.id,
                            "is_substitute": is_sub,
                            "class_start_at": class_start_utc,
                            "scheduled_for": scheduled_for_utc,
                        }

        # Cancel any PENDING reminders for target_date that are no longer in desired_by_key
        existing_pending = list(
            db.scalars(
                select(ScheduledReminder).where(
                    ScheduledReminder.occurrence_date == target_date,
                    ScheduledReminder.status == ReminderStatus.PENDING,
                )
            ).all()
        )
        cancelled = 0
        for rem in existing_pending:
            desired = desired_by_key.get(rem.idempotency_key)
            if desired is None or _as_utc(desired["scheduled_for"]) != _as_utc(rem.scheduled_for):
                rem.status = ReminderStatus.CANCELLED
                rem.skip_or_cancel_reason = (
                    "Cancelled during timetable/effective schedule reconciliation"
                )
                cancelled += 1

        # Create missing reminders
        existing_keys = set(
            db.scalars(
                select(ScheduledReminder.idempotency_key).where(
                    ScheduledReminder.occurrence_date == target_date,
                    ScheduledReminder.idempotency_key.in_(list(desired_by_key.keys())),
                )
            ).all()
        )
        created = 0
        for key, data in desired_by_key.items():
            if key in existing_keys:
                continue
            db.add(
                ScheduledReminder(
                    **data,
                    idempotency_key=key[:220],
                    status=ReminderStatus.PENDING,
                    attempt_count=0,
                )
            )
            created += 1

        db.commit()

        dispatched_now = 0
        skipped_late = 0
        if dispatch_due:
            dispatched_now, skipped_late = self.dispatch_due_reminders(
                db, now_utc=now_utc
            )

        return ReminderReconcileResultOut(
            target_date=target_date,
            scheduled_created=created,
            cancelled_obsolete=cancelled,
            dispatched_now=dispatched_now,
            skipped_late=skipped_late,
        )

    def dispatch_due_reminders(
        self, db: Session, *, now_utc: datetime | None = None, limit: int = 100
    ) -> tuple[int, int]:
        now_utc = now_utc or datetime.now(timezone.utc)
        tz = self._college_tz()

        stmt = (
            select(ScheduledReminder)
            .where(
                ScheduledReminder.status == ReminderStatus.PENDING,
                ScheduledReminder.scheduled_for <= now_utc,
            )
            .order_by(ScheduledReminder.scheduled_for.asc())
            .limit(limit)
        )
        try:
            stmt = stmt.with_for_update(skip_locked=True)
        except Exception:
            pass

        due = list(db.scalars(stmt).all())
        sent_count = 0
        skipped_count = 0

        for rem in due:
            tt = db.get(Timetable, rem.timetable_id)
            if tt is None or tt.status != TimetableStatus.PUBLISHED:
                rem.status = ReminderStatus.CANCELLED
                rem.skip_or_cancel_reason = "Timetable is no longer published"
                continue

            class_start_utc = _as_utc(rem.class_start_at)
            if now_utc >= class_start_utc:
                rem.status = ReminderStatus.SKIPPED
                rem.skip_or_cancel_reason = "Missed reminder window: class already started"
                skipped_count += 1
                continue

            sess = db.scalar(
                select(TimetableSession)
                .where(TimetableSession.id == rem.timetable_session_id)
                .options(
                    selectinload(TimetableSession.subject),
                    selectinload(TimetableSession.room),
                    selectinload(TimetableSession.section_links).selectinload(
                        TimetableSessionSection.section
                    ),
                )
            )
            if sess is None:
                rem.status = ReminderStatus.CANCELLED
                rem.skip_or_cancel_reason = "Session removed from timetable"
                continue

            rem.attempt_count += 1
            local_start = class_start_utc.astimezone(tz)
            time_str = local_start.strftime("%I:%M %p").lstrip("0")
            mins_left = max(1, round((class_start_utc - now_utc).total_seconds() / 60))
            subj_name = sess.subject.name if sess.subject else "Class"
            subj_code = sess.subject.code if sess.subject else "SUBJ"
            room_code = sess.room.code if sess.room else "Room"
            sec_labels = ", ".join(
                sorted(
                    f"Year {l.section.year_of_study} Section {l.section.name}"
                    for l in sess.section_links
                    if l.section
                )
            )
            eff_staff = db.get(Staff, rem.effective_staff_id) if rem.effective_staff_id else None

            if rem.recipient_role == "FACULTY":
                sub_tag = " (Substitute)" if rem.is_substitute else ""
                message = (
                    f"Your {subj_name} ({subj_code}){sub_tag} class for {sec_labels or 'assigned section'} "
                    f"starts in {mins_left} minute(s) at {time_str}. Room: {room_code} ({sess.session_type})."
                )
                action_url = "/faculty/substitutions" if rem.is_substitute else "/faculty/timetable"
            else:
                sub_note = (
                    f" Substitute faculty: {eff_staff.full_name}."
                    if rem.is_substitute and eff_staff
                    else ""
                )
                message = (
                    f"Your {subj_name} ({subj_code}) class starts in {mins_left} minute(s) at {time_str}. "
                    f"Room: {room_code} ({sess.session_type}).{sub_note}"
                )
                action_url = "/student/timetable"

            note = self.notify.create_idempotent(
                db,
                recipient_user_id=rem.recipient_user_id,
                title="Upcoming Class Reminder",
                message=message,
                notification_type=NotificationType.CLASS_REMINDER,
                idempotency_key=f"note:{rem.idempotency_key}",
                related_entity_type="scheduled_reminder",
                related_entity_id=rem.id,
                related_session_id=sess.id,
                priority="HIGH",
                action_url=action_url,
                extra_data={
                    "subject_code": subj_code,
                    "subject_name": subj_name,
                    "room_code": room_code,
                    "session_type": sess.session_type,
                    "start_time": time_str,
                    "is_substitute": rem.is_substitute,
                },
            )
            rem.status = ReminderStatus.SENT
            rem.sent_at = now_utc
            rem.notification_id = note.id
            sent_count += 1

        if due:
            db.commit()
        return sent_count, skipped_count

    def get_status_summary(self, db: Session) -> ReminderStatusSummaryOut:
        from sqlalchemy import func
        import socket

        settings = get_settings()
        policy = self.pref_svc.get_or_create_institution_policy(db)
        counts = {
            str(k.value if hasattr(k, "value") else k): int(v)
            for k, v in db.execute(
                select(ScheduledReminder.status, func.count()).group_by(
                    ScheduledReminder.status
                )
            ).all()
        }

        redis_ok = False
        try:
            host_port = settings.CELERY_BROKER_URL.split("://", 1)[-1].split("/")[0]
            host, port_s = (host_port.split(":") + ["6379"])[:2]
            with socket.create_connection((host, int(port_s)), timeout=0.5):
                redis_ok = True
        except Exception:
            redis_ok = False

        return ReminderStatusSummaryOut(
            college_timezone=settings.COLLEGE_TIMEZONE,
            lead_minutes=policy.reminder_lead_minutes,
            late_grace_minutes=policy.late_grace_minutes,
            pending_count=counts.get("PENDING", 0),
            sent_count=counts.get("SENT", 0),
            skipped_count=counts.get("SKIPPED", 0),
            cancelled_count=counts.get("CANCELLED", 0),
            failed_count=counts.get("FAILED", 0),
            embedded_scheduler_enabled=settings.ENABLE_EMBEDDED_SCHEDULER,
            celery_configured=True,
            redis_reachable=redis_ok,
        )

    def list_reminders(
        self,
        db: Session,
        *,
        target_date: date | None = None,
        status: ReminderStatus | None = None,
        limit: int = 100,
    ):
        from app.schemas.notification_system import ScheduledReminderOut

        stmt = select(ScheduledReminder)
        if target_date is not None:
            stmt = stmt.where(ScheduledReminder.occurrence_date == target_date)
        if status is not None:
            stmt = stmt.where(ScheduledReminder.status == status)
        rows = list(
            db.scalars(
                stmt.order_by(ScheduledReminder.scheduled_for.asc()).limit(limit)
            ).all()
        )
        return [ScheduledReminderOut.model_validate(r) for r in rows]
