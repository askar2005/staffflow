import uuid
from datetime import date

from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.leave_sub import (
    LeaveAffectedSession,
    LeaveApplication,
    LeaveApplicationStatus,
    LeaveApprovalHistory,
    LeaveTypeConfig,
    Notification,
    SubstituteAssignment,
    SubstituteAssignmentStatus,
)
from app.models.section import Section
from app.models.staff import Staff
from app.models.timetable import Timetable, TimetableSession, TimetableSessionSection, TimetableStatus


class LeaveSubRepository:
    def ensure_default_leave_types(self, db: Session) -> list[LeaveTypeConfig]:
        existing = list(
            db.scalars(select(LeaveTypeConfig).order_by(LeaveTypeConfig.name.asc())).all()
        )
        if existing:
            return existing

        defaults = [
            ("CASUAL", "Casual Leave", "Planned personal or casual absence.", 12, False, False),
            ("MEDICAL", "Medical Leave", "Health-related or medical recovery leave.", 10, True, False),
            ("PERSONAL", "Personal Leave", "Family or personal commitments.", 5, False, False),
            ("ON_DUTY", "On-Duty Leave", "Institutional duty, workshops, or university examinations.", 15, False, False),
            ("EMERGENCY", "Emergency Leave", "Urgent unforeseen absence requiring immediate cover.", 5, True, False),
            ("OTHER", "Other / Special Leave", "Special institutional leave approved by HOD.", None, False, False),
        ]
        created: list[LeaveTypeConfig] = []
        for code, name, desc_txt, quota, past, req_doc in defaults:
            item = LeaveTypeConfig(
                code=code,
                name=name,
                description=desc_txt,
                default_annual_quota=quota,
                allow_past_dates=past,
                requires_document=req_doc,
                is_active=True,
            )
            db.add(item)
            created.append(item)
        db.flush()
        return created

    def list_leave_types(self, db: Session, *, active_only: bool = False) -> list[LeaveTypeConfig]:
        self.ensure_default_leave_types(db)
        stmt = select(LeaveTypeConfig).order_by(LeaveTypeConfig.name.asc())
        if active_only:
            stmt = stmt.where(LeaveTypeConfig.is_active.is_(True))
        return list(db.scalars(stmt).all())

    def get_leave_type_by_code(self, db: Session, code: str) -> LeaveTypeConfig | None:
        self.ensure_default_leave_types(db)
        return db.scalar(
            select(LeaveTypeConfig).where(LeaveTypeConfig.code == code.strip().upper())
        )

    def get_leave_by_id(self, db: Session, leave_id: uuid.UUID) -> LeaveApplication | None:
        stmt = (
            select(LeaveApplication)
            .where(LeaveApplication.id == leave_id)
            .options(
                selectinload(LeaveApplication.staff).selectinload(Staff.department),
                selectinload(LeaveApplication.department),
                selectinload(LeaveApplication.approval_history).selectinload(
                    LeaveApprovalHistory.actor_user
                ),
                selectinload(LeaveApplication.affected_sessions).selectinload(
                    LeaveAffectedSession.subject
                ),
                selectinload(LeaveApplication.affected_sessions).selectinload(
                    LeaveAffectedSession.room
                ),
                selectinload(LeaveApplication.affected_sessions).selectinload(
                    LeaveAffectedSession.original_staff
                ),
                selectinload(LeaveApplication.affected_sessions)
                .selectinload(LeaveAffectedSession.assignments)
                .selectinload(SubstituteAssignment.substitute_staff),
            )
            .execution_options(populate_existing=True)
        )
        return db.scalar(stmt)

    def list_leaves(
        self,
        db: Session,
        *,
        staff_id: uuid.UUID | None = None,
        department_id: uuid.UUID | None = None,
        leave_type: str | None = None,
        status: LeaveApplicationStatus | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        search: str | None = None,
    ) -> list[LeaveApplication]:
        stmt = (
            select(LeaveApplication)
            .options(
                selectinload(LeaveApplication.staff).selectinload(Staff.department),
                selectinload(LeaveApplication.department),
                selectinload(LeaveApplication.affected_sessions).selectinload(
                    LeaveAffectedSession.assignments
                ),
            )
            .execution_options(populate_existing=True)
            .order_by(desc(LeaveApplication.created_at))
        )
        if staff_id is not None:
            stmt = stmt.where(LeaveApplication.staff_id == staff_id)
        if department_id is not None:
            stmt = stmt.where(LeaveApplication.department_id == department_id)
        if leave_type:
            stmt = stmt.where(LeaveApplication.leave_type == leave_type.strip().upper())
        if status is not None:
            stmt = stmt.where(LeaveApplication.status == status)
        if date_from is not None:
            stmt = stmt.where(LeaveApplication.end_date >= date_from)
        if date_to is not None:
            stmt = stmt.where(LeaveApplication.start_date <= date_to)
        if search:
            term = f"%{search.strip()}%"
            stmt = stmt.join(Staff, LeaveApplication.staff_id == Staff.id).where(
                or_(
                    LeaveApplication.application_code.ilike(term),
                    Staff.full_name.ilike(term),
                    Staff.staff_id.ilike(term),
                )
            )
        return list(db.scalars(stmt).all())

    def get_published_timetables(self, db: Session) -> list[Timetable]:
        stmt = (
            select(Timetable)
            .where(Timetable.status == TimetableStatus.PUBLISHED)
            .options(
                selectinload(Timetable.sessions).selectinload(TimetableSession.subject),
                selectinload(Timetable.sessions).selectinload(TimetableSession.staff),
                selectinload(Timetable.sessions).selectinload(TimetableSession.room),
                selectinload(Timetable.sessions)
                .selectinload(TimetableSession.section_links)
                .selectinload(TimetableSessionSection.section)
                .selectinload(Section.department),
            )
            .execution_options(populate_existing=True)
            .order_by(desc(Timetable.published_at), desc(Timetable.created_at))
        )
        return list(db.scalars(stmt).all())

    def get_assignment_by_id(
        self, db: Session, assignment_id: uuid.UUID
    ) -> SubstituteAssignment | None:
        stmt = (
            select(SubstituteAssignment)
            .where(SubstituteAssignment.id == assignment_id)
            .options(
                selectinload(SubstituteAssignment.affected_session).selectinload(
                    LeaveAffectedSession.leave_application
                ),
                selectinload(SubstituteAssignment.original_staff),
                selectinload(SubstituteAssignment.substitute_staff),
                selectinload(SubstituteAssignment.subject),
                selectinload(SubstituteAssignment.room),
                selectinload(SubstituteAssignment.leave_application),
            )
            .execution_options(populate_existing=True)
        )
        return db.scalar(stmt)

    def list_substitutions(
        self,
        db: Session,
        *,
        status: SubstituteAssignmentStatus | None = None,
        substitute_staff_id: uuid.UUID | None = None,
        original_staff_id: uuid.UUID | None = None,
        leave_application_id: uuid.UUID | None = None,
        session_date: date | None = None,
    ) -> list[SubstituteAssignment]:
        stmt = (
            select(SubstituteAssignment)
            .options(
                selectinload(SubstituteAssignment.original_staff),
                selectinload(SubstituteAssignment.substitute_staff),
                selectinload(SubstituteAssignment.subject),
                selectinload(SubstituteAssignment.room),
                selectinload(SubstituteAssignment.affected_session),
            )
            .execution_options(populate_existing=True)
            .order_by(
                SubstituteAssignment.session_date.asc(),
                SubstituteAssignment.start_period_number.asc(),
                SubstituteAssignment.recommendation_rank.asc().nullslast(),
            )
        )
        if status is not None:
            stmt = stmt.where(SubstituteAssignment.status == status)
        if substitute_staff_id is not None:
            stmt = stmt.where(SubstituteAssignment.substitute_staff_id == substitute_staff_id)
        if original_staff_id is not None:
            stmt = stmt.where(SubstituteAssignment.original_staff_id == original_staff_id)
        if leave_application_id is not None:
            stmt = stmt.where(SubstituteAssignment.leave_application_id == leave_application_id)
        if session_date is not None:
            stmt = stmt.where(SubstituteAssignment.session_date == session_date)
        return list(db.scalars(stmt).all())

    def list_notifications_for_user(
        self,
        db: Session,
        user_id: uuid.UUID,
        *,
        unread_only: bool = False,
        limit: int = 50,
    ) -> list[Notification]:
        stmt = (
            select(Notification)
            .where(Notification.recipient_user_id == user_id)
            .order_by(desc(Notification.created_at))
            .limit(limit)
        )
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
        return list(db.scalars(stmt).all())
