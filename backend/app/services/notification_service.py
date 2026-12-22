import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.department import Department
from app.models.leave_sub import (
    LeaveAffectedSession,
    LeaveApplication,
    Notification,
    NotificationType,
    SubstituteAssignment,
)
from app.models.notification_system import (
    DeliveryChannel,
    DeliveryStatus,
    NotificationDelivery,
    OutboxEvent,
    PushSubscription,
    ReminderStatus,
    ScheduledReminder,
)
from app.models.section import Section
from app.models.student import Student
from app.models.user import User, UserRole
from app.repositories.leave_sub_repo import LeaveSubRepository
from app.schemas.leave_sub import NotificationOut, UnreadCountOut
from app.schemas.notification_system import (
    DeliveryStatsOut,
    FailedDeliveryOut,
    HodNotificationDashboardOut,
    NotificationDeliveryOut,
    NotificationDetailOut,
    NotificationPageOut,
    PushSubscriptionCreate,
    PushSubscriptionOut,
    ReminderStatusSummaryOut,
    ScheduledReminderOut,
)
from app.services.notification_dispatcher import NotificationDispatcher
from app.services.notification_preferences import NotificationPreferenceService


def _infer_category(notification_type: NotificationType) -> str:
    val = notification_type.value
    if val == "CLASS_REMINDER":
        return "REMINDER"
    if val.startswith("TIMETABLE_") or val == "SCHEDULE_UPDATED":
        return "TIMETABLE"
    if val.startswith("SUBSTITUTE_") or val == "UNRESOLVED_SESSION":
        return "SUBSTITUTE"
    if val.startswith("LEAVE_"):
        return "LEAVE"
    if val.startswith("REPORT_") or val.startswith("INCIDENT_"):
        return "REPORT"
    return "GENERAL"


class NotificationService:
    """Persistent, idempotent multi-channel notifications for StaffFlow."""

    def __init__(self) -> None:
        self.repo = LeaveSubRepository()
        self.dispatcher = NotificationDispatcher()
        self.pref_svc = NotificationPreferenceService()

    def create_idempotent(
        self,
        db: Session,
        *,
        recipient_user_id: uuid.UUID,
        title: str,
        message: str,
        notification_type: NotificationType,
        idempotency_key: str,
        related_leave_id: uuid.UUID | None = None,
        related_session_id: uuid.UUID | None = None,
        related_entity_type: str | None = None,
        related_entity_id: uuid.UUID | None = None,
        category: str | None = None,
        priority: str = "NORMAL",
        action_url: str | None = None,
        extra_data: dict[str, Any] | None = None,
    ) -> Notification:
        existing = db.scalar(
            select(Notification).where(Notification.idempotency_key == idempotency_key)
        )
        if existing is not None:
            return existing

        note = Notification(
            recipient_user_id=recipient_user_id,
            title=title[:180],
            message=message,
            notification_type=notification_type,
            category=category or _infer_category(notification_type),
            priority=priority,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            related_leave_id=related_leave_id,
            related_session_id=related_session_id,
            action_url=action_url,
            idempotency_key=idempotency_key[:200],
            is_read=False,
            extra_data=extra_data,
        )
        db.add(note)
        db.flush()
        self.dispatcher.dispatch_notification(db, note)
        return note

    def _get_department_hod_users(
        self, db: Session, department_id: uuid.UUID
    ) -> list[User]:
        dept = db.get(Department, department_id)
        hod_users: list[User] = []
        if dept and dept.hod_user_id:
            u = db.get(User, dept.hod_user_id)
            if u and u.is_active:
                hod_users.append(u)
        if not hod_users:
            hod_users = list(
                db.scalars(
                    select(User).where(User.role == UserRole.HOD, User.is_active.is_(True))
                ).all()
            )
        return hod_users

    def _get_students_for_sections(
        self, db: Session, section_ids: list[str]
    ) -> list[Student]:
        if not section_ids:
            return []
        sec_uuids = [uuid.UUID(s) for s in section_ids]
        sections = list(db.scalars(select(Section).where(Section.id.in_(sec_uuids))).all())
        if not sections:
            return []

        students: list[Student] = []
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
            students.extend(matched)
        return students

    # ------------------------------------------------------------------
    # Event Publishers
    # ------------------------------------------------------------------

    def notify_leave_submitted(
        self, db: Session, leave: LeaveApplication, staff_name: str
    ) -> None:
        if leave.staff and leave.staff.user_id:
            self.create_idempotent(
                db,
                recipient_user_id=leave.staff.user_id,
                title="Leave Application Submitted",
                message=(
                    f"Your {leave.leave_type.title()} leave request ({leave.application_code}) "
                    f"from {leave.start_date.isoformat()} to {leave.end_date.isoformat()} is pending HOD approval."
                ),
                notification_type=NotificationType.LEAVE_SUBMITTED,
                idempotency_key=f"leave:{leave.id}:submitted:fac:{leave.staff.user_id}",
                related_leave_id=leave.id,
                action_url="/faculty/leaves",
            )

        for hod in self._get_department_hod_users(db, leave.department_id):
            self.create_idempotent(
                db,
                recipient_user_id=hod.id,
                title=f"New Leave Request from {staff_name}",
                message=(
                    f"{staff_name} submitted {leave.leave_type.title()} leave ({leave.application_code}) "
                    f"for {leave.start_date.isoformat()} to {leave.end_date.isoformat()}."
                ),
                notification_type=NotificationType.LEAVE_SUBMITTED,
                idempotency_key=f"leave:{leave.id}:submitted:hod:{hod.id}",
                related_leave_id=leave.id,
                action_url=f"/admin/leaves/{leave.id}",
            )

    def notify_leave_approved(
        self,
        db: Session,
        leave: LeaveApplication,
        affected_sessions: list[LeaveAffectedSession],
        unresolved_count: int,
    ) -> None:
        if leave.staff and leave.staff.user_id:
            self.create_idempotent(
                db,
                recipient_user_id=leave.staff.user_id,
                title="Leave Application Approved",
                message=(
                    f"Your leave ({leave.application_code}) from {leave.start_date.isoformat()} "
                    f"to {leave.end_date.isoformat()} was approved. {len(affected_sessions)} affected class(es) detected."
                ),
                notification_type=NotificationType.LEAVE_APPROVED,
                idempotency_key=f"leave:{leave.id}:approved:fac:{leave.staff.user_id}",
                related_leave_id=leave.id,
                action_url="/faculty/leaves",
            )

        if unresolved_count > 0:
            for hod in self._get_department_hod_users(db, leave.department_id):
                self.create_idempotent(
                    db,
                    recipient_user_id=hod.id,
                    title="Unresolved Affected Sessions Require Attention",
                    message=(
                        f"Leave {leave.application_code} has {unresolved_count} affected session(s) "
                        "without an automatic eligible substitute."
                    ),
                    notification_type=NotificationType.UNRESOLVED_SESSION,
                    idempotency_key=f"leave:{leave.id}:unresolved:{unresolved_count}:hod:{hod.id}",
                    related_leave_id=leave.id,
                    action_url=f"/admin/leaves/{leave.id}",
                )

        # Notify affected students about scheduled faculty absence (NO private reason!)
        for aff in affected_sessions:
            subj_code = aff.subject.code if aff.subject else "Class"
            for stu in self._get_students_for_sections(db, aff.participating_section_ids):
                self.create_idempotent(
                    db,
                    recipient_user_id=stu.user_id,
                    title=f"Class Schedule Update: {subj_code}",
                    message=(
                        f"Your {subj_code} session on {aff.session_date.isoformat()} "
                        f"Period {aff.start_period_number} is awaiting substitute allocation."
                    ),
                    notification_type=NotificationType.SCHEDULE_UPDATED,
                    idempotency_key=f"aff:{aff.id}:leave_approved:stu:{stu.user_id}",
                    related_leave_id=leave.id,
                    related_session_id=aff.timetable_session_id,
                    action_url="/student/timetable",
                )

    def notify_leave_rejected(self, db: Session, leave: LeaveApplication) -> None:
        if leave.staff and leave.staff.user_id:
            self.create_idempotent(
                db,
                recipient_user_id=leave.staff.user_id,
                title="Leave Application Rejected",
                message=(
                    f"Your leave ({leave.application_code}) was rejected by the HOD. "
                    f"Comment: {leave.hod_comment or 'No additional comment.'}"
                ),
                notification_type=NotificationType.LEAVE_REJECTED,
                idempotency_key=f"leave:{leave.id}:rejected:fac:{leave.staff.user_id}",
                related_leave_id=leave.id,
                action_url="/faculty/leaves",
            )

    def notify_cancellation_requested(
        self, db: Session, leave: LeaveApplication, staff_name: str
    ) -> None:
        for hod in self._get_department_hod_users(db, leave.department_id):
            self.create_idempotent(
                db,
                recipient_user_id=hod.id,
                title=f"Leave Cancellation Request ({leave.application_code})",
                message=(
                    f"{staff_name} requested cancellation of approved leave {leave.application_code} "
                    f"({leave.start_date.isoformat()} to {leave.end_date.isoformat()})."
                ),
                notification_type=NotificationType.LEAVE_CANCEL_REQUESTED,
                idempotency_key=f"leave:{leave.id}:cancel_req:hod:{hod.id}",
                related_leave_id=leave.id,
                action_url=f"/admin/leaves/{leave.id}",
            )

    def notify_leave_cancelled(
        self,
        db: Session,
        leave: LeaveApplication,
        affected_sessions: list[LeaveAffectedSession],
        sub_staff_user_ids: list[uuid.UUID],
    ) -> None:
        if leave.staff and leave.staff.user_id:
            self.create_idempotent(
                db,
                recipient_user_id=leave.staff.user_id,
                title="Leave Application Cancelled",
                message=f"Leave {leave.application_code} has been cancelled and regular classes restored.",
                notification_type=NotificationType.LEAVE_CANCELLED,
                idempotency_key=f"leave:{leave.id}:cancelled:fac:{leave.staff.user_id}",
                related_leave_id=leave.id,
                action_url="/faculty/leaves",
            )
        for uid in set(sub_staff_user_ids):
            self.create_idempotent(
                db,
                recipient_user_id=uid,
                title="Substitute Assignment Cancelled",
                message=f"Leave {leave.application_code} was cancelled; your substitute class assignment is released.",
                notification_type=NotificationType.SUBSTITUTE_CANCELLED,
                idempotency_key=f"leave:{leave.id}:cancelled:sub:{uid}",
                related_leave_id=leave.id,
                action_url="/faculty/substitutions",
            )
        for aff in affected_sessions:
            subj_code = aff.subject.code if aff.subject else "Class"
            for stu in self._get_students_for_sections(db, aff.participating_section_ids):
                self.create_idempotent(
                    db,
                    recipient_user_id=stu.user_id,
                    title=f"Regular Faculty Restored: {subj_code}",
                    message=(
                        f"Your {subj_code} session on {aff.session_date.isoformat()} "
                        f"Period {aff.start_period_number} has been restored to regular timetable schedule."
                    ),
                    notification_type=NotificationType.SCHEDULE_UPDATED,
                    idempotency_key=f"aff:{aff.id}:restored:stu:{stu.user_id}",
                    related_leave_id=leave.id,
                    related_session_id=aff.timetable_session_id,
                    action_url="/student/timetable",
                )

    def notify_substitute_confirmed(
        self, db: Session, assignment: SubstituteAssignment
    ) -> None:
        subj_code = assignment.subject.code if assignment.subject else "Subject"
        room_code = assignment.room.code if assignment.room else "Room"
        sub_name = (
            assignment.substitute_staff.full_name
            if assignment.substitute_staff
            else "Substitute Faculty"
        )
        orig_name = (
            assignment.original_staff.full_name if assignment.original_staff else "Faculty"
        )

        if assignment.original_staff and assignment.original_staff.user_id:
            self.create_idempotent(
                db,
                recipient_user_id=assignment.original_staff.user_id,
                title=f"Substitute Confirmed: {subj_code}",
                message=(
                    f"{sub_name} is confirmed to cover {subj_code} on {assignment.session_date.isoformat()} "
                    f"Period {assignment.start_period_number} in {room_code}."
                ),
                notification_type=NotificationType.SUBSTITUTE_CONFIRMED,
                idempotency_key=f"sub:{assignment.id}:confirmed:orig:{assignment.original_staff.user_id}",
                related_leave_id=assignment.leave_application_id,
                related_session_id=assignment.timetable_session_id,
                action_url="/faculty/leaves",
            )

        if assignment.substitute_staff and assignment.substitute_staff.user_id:
            self.create_idempotent(
                db,
                recipient_user_id=assignment.substitute_staff.user_id,
                title=f"New Substitute Class Assigned: {subj_code}",
                message=(
                    f"You have been confirmed to teach {subj_code} (covering {orig_name}) on "
                    f"{assignment.session_date.isoformat()} Period {assignment.start_period_number} in {room_code}."
                ),
                notification_type=NotificationType.SUBSTITUTE_ASSIGNED,
                idempotency_key=f"sub:{assignment.id}:confirmed:sub:{assignment.substitute_staff.user_id}",
                related_leave_id=assignment.leave_application_id,
                related_session_id=assignment.timetable_session_id,
                action_url="/faculty/substitutions",
            )

        # Student notification — schedule update ONLY, zero confidential leave reason
        for stu in self._get_students_for_sections(db, assignment.participating_section_ids):
            self.create_idempotent(
                db,
                recipient_user_id=stu.user_id,
                title=f"Substitute Assigned for {subj_code}",
                message=(
                    f"{sub_name} will take your {subj_code} class on {assignment.session_date.isoformat()} "
                    f"Period {assignment.start_period_number} in {room_code}."
                ),
                notification_type=NotificationType.SCHEDULE_UPDATED,
                idempotency_key=f"sub:{assignment.id}:confirmed:stu:{stu.user_id}",
                related_leave_id=assignment.leave_application_id,
                related_session_id=assignment.timetable_session_id,
                action_url="/student/timetable",
            )

    def notify_substitute_cancelled(
        self, db: Session, assignment: SubstituteAssignment
    ) -> None:
        subj_code = assignment.subject.code if assignment.subject else "Subject"
        if assignment.substitute_staff and assignment.substitute_staff.user_id:
            self.create_idempotent(
                db,
                recipient_user_id=assignment.substitute_staff.user_id,
                title=f"Substitute Assignment Revoked: {subj_code}",
                message=(
                    f"Your substitute assignment for {subj_code} on {assignment.session_date.isoformat()} "
                    f"Period {assignment.start_period_number} has been cancelled."
                ),
                notification_type=NotificationType.SUBSTITUTE_CANCELLED,
                idempotency_key=f"sub:{assignment.id}:revoked:sub:{assignment.substitute_staff.user_id}",
                related_leave_id=assignment.leave_application_id,
                related_session_id=assignment.timetable_session_id,
                action_url="/faculty/substitutions",
            )
        for stu in self._get_students_for_sections(db, assignment.participating_section_ids):
            self.create_idempotent(
                db,
                recipient_user_id=stu.user_id,
                title=f"Class Schedule Update: {subj_code}",
                message=(
                    f"Substitute assignment for {subj_code} on {assignment.session_date.isoformat()} "
                    f"Period {assignment.start_period_number} was updated."
                ),
                notification_type=NotificationType.SCHEDULE_UPDATED,
                idempotency_key=f"sub:{assignment.id}:revoked:stu:{stu.user_id}",
                related_leave_id=assignment.leave_application_id,
                related_session_id=assignment.timetable_session_id,
                action_url="/student/timetable",
            )

    # ------------------------------------------------------------------
    # User Notification Queries
    # ------------------------------------------------------------------

    def list_my_notifications(
        self,
        db: Session,
        actor: User,
        *,
        unread_only: bool = False,
        limit: int = 50,
    ) -> list[NotificationOut]:
        items = self.repo.list_notifications_for_user(
            db, actor.id, unread_only=unread_only, limit=limit
        )
        return [NotificationOut.model_validate(n) for n in items]

    def get_unread_count(self, db: Session, actor: User) -> UnreadCountOut:
        count = (
            db.scalar(
                select(func.count())
                .select_from(Notification)
                .where(
                    Notification.recipient_user_id == actor.id,
                    Notification.is_read.is_(False),
                )
            )
            or 0
        )
        return UnreadCountOut(unread_count=int(count))

    def mark_read(
        self, db: Session, notification_id: uuid.UUID, actor: User
    ) -> NotificationOut:
        note = db.get(Notification, notification_id)
        if note is None:
            raise NotFoundError("Notification not found.")
        if note.recipient_user_id != actor.id:
            raise ForbiddenError("You can only modify your own notifications.")
        if not note.is_read:
            note.is_read = True
            note.read_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(note)
        return NotificationOut.model_validate(note)

    def mark_all_read(self, db: Session, actor: User) -> UnreadCountOut:
        now = datetime.now(timezone.utc)
        db.execute(
            update(Notification)
            .where(
                Notification.recipient_user_id == actor.id,
                Notification.is_read.is_(False),
            )
            .values(is_read=True, read_at=now)
        )
        db.commit()
        return UnreadCountOut(unread_count=0)

    def notify_cancellation_rejected(
        self, db: Session, leave: LeaveApplication, hod_comment: str | None = None
    ) -> None:
        if leave.staff and leave.staff.user_id:
            self.create_idempotent(
                db,
                recipient_user_id=leave.staff.user_id,
                title="Leave Cancellation Request Rejected",
                message=(
                    f"Your cancellation request for leave {leave.application_code} was rejected. "
                    f"Comment: {hod_comment or leave.hod_comment or 'No additional comment.'}"
                ),
                notification_type=NotificationType.LEAVE_CANCEL_REJECTED,
                idempotency_key=f"leave:{leave.id}:cancel_rejected:fac:{leave.staff.user_id}",
                related_leave_id=leave.id,
                action_url="/faculty/leaves",
            )

    def notify_substitute_replaced(
        self,
        db: Session,
        old_assignment: SubstituteAssignment,
        new_assignment: SubstituteAssignment,
    ) -> None:
        subj_code = new_assignment.subject.code if new_assignment.subject else "Subject"
        room_code = new_assignment.room.code if new_assignment.room else "Room"
        new_sub_name = (
            new_assignment.substitute_staff.full_name
            if new_assignment.substitute_staff
            else "Substitute Faculty"
        )
        orig_name = (
            new_assignment.original_staff.full_name
            if new_assignment.original_staff
            else "Faculty"
        )

        if old_assignment.substitute_staff and old_assignment.substitute_staff.user_id:
            self.create_idempotent(
                db,
                recipient_user_id=old_assignment.substitute_staff.user_id,
                title=f"Substitute Assignment Reassigned: {subj_code}",
                message=(
                    f"Your substitute assignment for {subj_code} on {old_assignment.session_date.isoformat()} "
                    f"Period {old_assignment.start_period_number} has been reassigned to another faculty member."
                ),
                notification_type=NotificationType.SUBSTITUTE_CANCELLED,
                idempotency_key=f"sub:{old_assignment.id}:replaced_by:{new_assignment.id}:old:{old_assignment.substitute_staff.user_id}",
                related_leave_id=old_assignment.leave_application_id,
                related_session_id=old_assignment.timetable_session_id,
                action_url="/faculty/substitutions",
            )

        if new_assignment.substitute_staff and new_assignment.substitute_staff.user_id:
            self.create_idempotent(
                db,
                recipient_user_id=new_assignment.substitute_staff.user_id,
                title=f"New Substitute Class Assigned: {subj_code}",
                message=(
                    f"You have been assigned to handle {subj_code} (covering {orig_name}) on "
                    f"{new_assignment.session_date.isoformat()} Period {new_assignment.start_period_number} in {room_code}."
                ),
                notification_type=NotificationType.SUBSTITUTE_ASSIGNED,
                idempotency_key=f"sub:{new_assignment.id}:replaced_new:{new_assignment.substitute_staff.user_id}",
                related_leave_id=new_assignment.leave_application_id,
                related_session_id=new_assignment.timetable_session_id,
                action_url="/faculty/substitutions",
            )

        for stu in self._get_students_for_sections(db, new_assignment.participating_section_ids):
            self.create_idempotent(
                db,
                recipient_user_id=stu.user_id,
                title=f"Updated Substitute Faculty: {subj_code}",
                message=(
                    f"{new_sub_name} will handle your {subj_code} class on "
                    f"{new_assignment.session_date.isoformat()} Period {new_assignment.start_period_number} in {room_code}."
                ),
                notification_type=NotificationType.SUBSTITUTE_REPLACED,
                idempotency_key=f"sub:{new_assignment.id}:replaced_stu:{stu.user_id}",
                related_leave_id=new_assignment.leave_application_id,
                related_session_id=new_assignment.timetable_session_id,
                action_url="/student/timetable",
            )

    def _to_detail_out(self, db: Session, note: Notification) -> NotificationDetailOut:
        deliveries = list(
            db.scalars(
                select(NotificationDelivery).where(
                    NotificationDelivery.notification_id == note.id
                )
            ).all()
        )
        out = NotificationDetailOut.model_validate(note)
        out.deliveries = [NotificationDeliveryOut.model_validate(d) for d in deliveries]
        return out

    def list_my_notifications_paginated(
        self,
        db: Session,
        actor: User,
        *,
        unread_only: bool = False,
        category: str | None = None,
        search: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> NotificationPageOut:
        stmt = select(Notification).where(Notification.recipient_user_id == actor.id)
        count_stmt = (
            select(func.count())
            .select_from(Notification)
            .where(Notification.recipient_user_id == actor.id)
        )
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
            count_stmt = count_stmt.where(Notification.is_read.is_(False))
        if category and category.upper() != "ALL":
            cat = category.upper()
            stmt = stmt.where(Notification.category == cat)
            count_stmt = count_stmt.where(Notification.category == cat)
        if search and search.strip():
            term = f"%{search.strip()}%"
            cond = or_(Notification.title.ilike(term), Notification.message.ilike(term))
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)

        total = int(db.scalar(count_stmt) or 0)
        unread = self.get_unread_count(db, actor).unread_count
        rows = list(
            db.scalars(
                stmt.order_by(Notification.created_at.desc()).offset(offset).limit(limit)
            ).all()
        )
        return NotificationPageOut(
            items=[self._to_detail_out(db, r) for r in rows],
            total=total,
            unread_count=unread,
            limit=limit,
            offset=offset,
        )

    def get_notification_detail(
        self, db: Session, notification_id: uuid.UUID, actor: User
    ) -> NotificationDetailOut:
        note = db.get(Notification, notification_id)
        if note is None:
            raise NotFoundError("Notification not found.")
        if note.recipient_user_id != actor.id:
            raise ForbiddenError("You can only view your own notifications.")
        return self._to_detail_out(db, note)

    # ------------------------------------------------------------------
    # Push Subscriptions
    # ------------------------------------------------------------------

    def register_push_subscription(
        self,
        db: Session,
        actor: User,
        payload: PushSubscriptionCreate,
        user_agent: str | None = None,
    ) -> PushSubscriptionOut:
        token_hash = hashlib.sha256(payload.endpoint_or_token.encode("utf-8")).hexdigest()
        existing = db.scalar(
            select(PushSubscription).where(
                PushSubscription.user_id == actor.id,
                PushSubscription.channel == payload.channel,
                PushSubscription.token_hash == token_hash,
            )
        )
        if existing is not None:
            existing.endpoint_or_token = payload.endpoint_or_token
            existing.p256dh_key = payload.p256dh_key
            existing.auth_key = payload.auth_key
            existing.device_label = payload.device_label
            existing.user_agent = user_agent[:250] if user_agent else existing.user_agent
            existing.is_active = True
            db.commit()
            db.refresh(existing)
            return PushSubscriptionOut.model_validate(existing)

        sub = PushSubscription(
            user_id=actor.id,
            channel=payload.channel,
            endpoint_or_token=payload.endpoint_or_token,
            token_hash=token_hash,
            p256dh_key=payload.p256dh_key,
            auth_key=payload.auth_key,
            device_label=payload.device_label,
            user_agent=user_agent[:250] if user_agent else None,
            is_active=True,
        )
        db.add(sub)
        db.commit()
        db.refresh(sub)
        return PushSubscriptionOut.model_validate(sub)

    def unsubscribe_push(
        self, db: Session, actor: User, endpoint_or_token: str
    ) -> dict[str, bool]:
        token_hash = hashlib.sha256(endpoint_or_token.encode("utf-8")).hexdigest()
        subs = list(
            db.scalars(
                select(PushSubscription).where(
                    PushSubscription.user_id == actor.id,
                    PushSubscription.token_hash == token_hash,
                )
            ).all()
        )
        for s in subs:
            s.is_active = False
        db.commit()
        return {"unsubscribed": True}

    def list_my_push_subscriptions(
        self, db: Session, actor: User
    ) -> list[PushSubscriptionOut]:
        subs = list(
            db.scalars(
                select(PushSubscription)
                .where(
                    PushSubscription.user_id == actor.id,
                    PushSubscription.is_active.is_(True),
                )
                .order_by(PushSubscription.created_at.desc())
            ).all()
        )
        return [PushSubscriptionOut.model_validate(s) for s in subs]

    # ------------------------------------------------------------------
    # HOD Delivery Monitoring & Retention
    # ------------------------------------------------------------------

    def get_hod_delivery_stats(self, db: Session) -> DeliveryStatsOut:
        total_notes = int(db.scalar(select(func.count()).select_from(Notification)) or 0)
        unread_notes = int(
            db.scalar(
                select(func.count())
                .select_from(Notification)
                .where(Notification.is_read.is_(False))
            )
            or 0
        )
        deliveries_by_status = {
            str(k.value if hasattr(k, "value") else k): int(v)
            for k, v in db.execute(
                select(NotificationDelivery.status, func.count()).group_by(
                    NotificationDelivery.status
                )
            ).all()
        }
        deliveries_by_channel = {
            str(k.value if hasattr(k, "value") else k): int(v)
            for k, v in db.execute(
                select(NotificationDelivery.channel, func.count()).group_by(
                    NotificationDelivery.channel
                )
            ).all()
        }
        reminders_by_status = {
            str(k.value if hasattr(k, "value") else k): int(v)
            for k, v in db.execute(
                select(ScheduledReminder.status, func.count()).group_by(
                    ScheduledReminder.status
                )
            ).all()
        }
        outbox_by_status = {
            str(k.value if hasattr(k, "value") else k): int(v)
            for k, v in db.execute(
                select(OutboxEvent.status, func.count()).group_by(OutboxEvent.status)
            ).all()
        }
        return DeliveryStatsOut(
            total_notifications=total_notes,
            unread_notifications=unread_notes,
            deliveries_by_status=deliveries_by_status,
            deliveries_by_channel=deliveries_by_channel,
            reminders_by_status=reminders_by_status,
            outbox_by_status=outbox_by_status,
            capabilities=self.pref_svc.get_channel_capabilities(),
        )

    def list_failed_deliveries(
        self, db: Session, limit: int = 50
    ) -> list[FailedDeliveryOut]:
        rows = list(
            db.execute(
                select(NotificationDelivery, Notification)
                .join(Notification, NotificationDelivery.notification_id == Notification.id)
                .where(
                    NotificationDelivery.status.in_(
                        [DeliveryStatus.FAILED, DeliveryStatus.DEAD_LETTER]
                    )
                )
                .order_by(NotificationDelivery.updated_at.desc())
                .limit(limit)
            ).all()
        )
        return [
            FailedDeliveryOut(
                delivery_id=d.id,
                notification_id=n.id,
                recipient_user_id=n.recipient_user_id,
                notification_title=n.title,
                notification_type=n.notification_type,
                channel=d.channel,
                status=d.status,
                attempt_count=d.attempt_count,
                max_attempts=d.max_attempts,
                last_attempt_at=d.last_attempt_at,
                next_retry_at=d.next_retry_at,
                failure_reason=d.failure_reason,
            )
            for d, n in rows
        ]

    def get_hod_dashboard(
        self, db: Session, reminder_summary: ReminderStatusSummaryOut
    ) -> HodNotificationDashboardOut:
        stats = self.get_hod_delivery_stats(db)
        failed = self.list_failed_deliveries(db, limit=25)
        recent_rows = list(
            db.scalars(
                select(Notification)
                .order_by(Notification.created_at.desc())
                .limit(20)
            ).all()
        )
        upcoming_rows = list(
            db.scalars(
                select(ScheduledReminder)
                .where(ScheduledReminder.status == ReminderStatus.PENDING)
                .order_by(ScheduledReminder.scheduled_for.asc())
                .limit(25)
            ).all()
        )
        return HodNotificationDashboardOut(
            stats=stats,
            reminder_summary=reminder_summary,
            recent_alerts=[self._to_detail_out(db, r) for r in recent_rows],
            failed_deliveries=failed,
            upcoming_reminders=[
                ScheduledReminderOut.model_validate(u) for u in upcoming_rows
            ],
        )

    def cleanup_expired_notifications(self, db: Session) -> int:
        policy = self.pref_svc.get_or_create_institution_policy(db)
        days = max(7, policy.retention_days or get_settings().NOTIFICATION_RETENTION_DAYS)
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        old_notes = list(
            db.scalars(
                select(Notification).where(
                    Notification.is_read.is_(True),
                    Notification.created_at < cutoff,
                )
            ).all()
        )
        count = len(old_notes)
        for n in old_notes:
            db.delete(n)
        if count:
            db.commit()
        return count
