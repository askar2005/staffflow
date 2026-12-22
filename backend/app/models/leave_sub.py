import enum
import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.department import Department
    from app.models.room import Room
    from app.models.staff import Staff
    from app.models.subject import Subject
    from app.models.timetable import Timetable, TimetableSession
    from app.models.user import User


class LeaveApplicationStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class CancellationRequestStatus(str, enum.Enum):
    NONE = "NONE"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class SubstituteAssignmentStatus(str, enum.Enum):
    PENDING_RECOMMENDATION = "PENDING_RECOMMENDATION"
    AWAITING_HOD_CONFIRMATION = "AWAITING_HOD_CONFIRMATION"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"
    UNRESOLVED = "UNRESOLVED"


class NotificationType(str, enum.Enum):
    LEAVE_SUBMITTED = "LEAVE_SUBMITTED"
    LEAVE_APPROVED = "LEAVE_APPROVED"
    LEAVE_REJECTED = "LEAVE_REJECTED"
    LEAVE_CANCEL_REQUESTED = "LEAVE_CANCEL_REQUESTED"
    LEAVE_CANCELLED = "LEAVE_CANCELLED"
    LEAVE_CANCEL_REJECTED = "LEAVE_CANCEL_REJECTED"
    SUBSTITUTE_RECOMMENDED = "SUBSTITUTE_RECOMMENDED"
    SUBSTITUTE_ASSIGNED = "SUBSTITUTE_ASSIGNED"
    SUBSTITUTE_CONFIRMED = "SUBSTITUTE_CONFIRMED"
    SUBSTITUTE_CANCELLED = "SUBSTITUTE_CANCELLED"
    SUBSTITUTE_REPLACED = "SUBSTITUTE_REPLACED"
    SCHEDULE_UPDATED = "SCHEDULE_UPDATED"
    UNRESOLVED_SESSION = "UNRESOLVED_SESSION"
    CLASS_REMINDER = "CLASS_REMINDER"
    TIMETABLE_PUBLISHED = "TIMETABLE_PUBLISHED"
    TIMETABLE_UPDATED = "TIMETABLE_UPDATED"
    TIMETABLE_SESSION_CANCELLED = "TIMETABLE_SESSION_CANCELLED"
    TIMETABLE_SESSION_RESTORED = "TIMETABLE_SESSION_RESTORED"
    SYSTEM_ALERT = "SYSTEM_ALERT"
    REPORT_SUBMITTED = "REPORT_SUBMITTED"
    REPORT_INFO_REQUESTED = "REPORT_INFO_REQUESTED"
    REPORT_INFO_RECEIVED = "REPORT_INFO_RECEIVED"
    REPORT_VERIFIED = "REPORT_VERIFIED"
    REPORT_REJECTED = "REPORT_REJECTED"
    REPORT_RESOLVED = "REPORT_RESOLVED"
    REPORT_REOPENED = "REPORT_REOPENED"
    REPORT_CLOSED = "REPORT_CLOSED"
    REPORT_CLARIFICATION_REQUESTED = "REPORT_CLARIFICATION_REQUESTED"
    REPORT_FACULTY_RESPONDED = "REPORT_FACULTY_RESPONDED"
    INCIDENT_GROUPED = "INCIDENT_GROUPED"
    INCIDENT_HIGH_PRIORITY = "INCIDENT_HIGH_PRIORITY"


class LeaveTypeConfig(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "leave_types"

    code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    default_annual_quota: Mapped[int | None] = mapped_column(Integer, nullable=True)
    allow_past_dates: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_document: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)


class LeaveApplication(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "leave_applications"
    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="leave_end_after_start"),
        CheckConstraint(
            "NOT is_partial_day OR (start_period_number IS NOT NULL AND end_period_number IS NOT NULL AND end_period_number >= start_period_number AND start_period_number >= 1)",
            name="leave_partial_period_valid",
        ),
    )

    application_code: Mapped[str] = mapped_column(
        String(40), unique=True, index=True, nullable=False
    )
    staff_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    leave_type_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("leave_types.id", ondelete="SET NULL"),
        nullable=True,
    )
    leave_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    is_partial_day: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    start_period_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_period_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)

    attachment_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    attachment_mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    attachment_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attachment_storage_path: Mapped[str | None] = mapped_column(String(500), nullable=True)

    status: Mapped[LeaveApplicationStatus] = mapped_column(
        Enum(LeaveApplicationStatus, name="leave_application_status_enum"),
        default=LeaveApplicationStatus.DRAFT,
        index=True,
        nullable=False,
    )
    cancellation_request_status: Mapped[CancellationRequestStatus] = mapped_column(
        Enum(CancellationRequestStatus, name="leave_cancel_request_status_enum"),
        default=CancellationRequestStatus.NONE,
        nullable=False,
    )
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    hod_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    staff: Mapped["Staff"] = relationship(foreign_keys=[staff_id])
    department: Mapped["Department"] = relationship(foreign_keys=[department_id])
    leave_type_config: Mapped["LeaveTypeConfig | None"] = relationship()
    reviewed_by_user: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by_user_id])
    approval_history: Mapped[list["LeaveApprovalHistory"]] = relationship(
        back_populates="leave_application",
        cascade="all, delete-orphan",
        order_by="LeaveApprovalHistory.created_at.desc()",
    )
    affected_sessions: Mapped[list["LeaveAffectedSession"]] = relationship(
        back_populates="leave_application",
        cascade="all, delete-orphan",
        order_by="(LeaveAffectedSession.session_date, LeaveAffectedSession.start_period_number)",
    )


class LeaveApprovalHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "leave_approval_history"

    leave_application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leave_applications.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    leave_application: Mapped["LeaveApplication"] = relationship(back_populates="approval_history")
    actor_user: Mapped["User | None"] = relationship(foreign_keys=[actor_user_id])


class LeaveAffectedSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "leave_affected_sessions"
    __table_args__ = (
        UniqueConstraint(
            "leave_application_id",
            "timetable_session_id",
            "session_date",
            name="uq_leave_affected_session_date",
        ),
    )

    leave_application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leave_applications.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    timetable_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timetables.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    timetable_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timetable_sessions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    original_staff_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT"),
        nullable=False,
    )
    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="RESTRICT"),
        nullable=False,
    )
    session_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    day_name: Mapped[str] = mapped_column(String(20), nullable=False)
    start_period_number: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_periods: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    session_type: Mapped[str] = mapped_column(String(20), nullable=False)
    is_combined_lab: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    participating_section_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    status: Mapped[SubstituteAssignmentStatus] = mapped_column(
        Enum(SubstituteAssignmentStatus, name="substitute_assignment_status_enum"),
        default=SubstituteAssignmentStatus.PENDING_RECOMMENDATION,
        index=True,
        nullable=False,
    )

    leave_application: Mapped["LeaveApplication"] = relationship(
        back_populates="affected_sessions"
    )
    timetable: Mapped["Timetable"] = relationship()
    timetable_session: Mapped["TimetableSession"] = relationship()
    original_staff: Mapped["Staff"] = relationship(foreign_keys=[original_staff_id])
    subject: Mapped["Subject"] = relationship()
    room: Mapped["Room"] = relationship()
    assignments: Mapped[list["SubstituteAssignment"]] = relationship(
        back_populates="affected_session",
        cascade="all, delete-orphan",
        order_by="SubstituteAssignment.recommendation_rank.asc().nullslast()",
    )


class SubstituteAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "substitute_assignments"

    affected_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leave_affected_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    leave_application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leave_applications.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    timetable_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timetables.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    timetable_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timetable_sessions.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    original_staff_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    substitute_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT"),
        nullable=False,
    )
    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="RESTRICT"),
        nullable=False,
    )
    session_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    start_period_number: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    duration_periods: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    participating_section_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    status: Mapped[SubstituteAssignmentStatus] = mapped_column(
        Enum(SubstituteAssignmentStatus, name="substitute_assignment_status_enum", create_type=False),
        default=SubstituteAssignmentStatus.AWAITING_HOD_CONFIRMATION,
        index=True,
        nullable=False,
    )
    active_confirmation_key: Mapped[str | None] = mapped_column(
        String(120), unique=True, nullable=True
    )
    recommendation_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    recommendation_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reasoning: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    score_breakdown: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)

    affected_session: Mapped["LeaveAffectedSession"] = relationship(back_populates="assignments")
    leave_application: Mapped["LeaveApplication"] = relationship()
    timetable: Mapped["Timetable"] = relationship()
    timetable_session: Mapped["TimetableSession"] = relationship()
    original_staff: Mapped["Staff"] = relationship(foreign_keys=[original_staff_id])
    substitute_staff: Mapped["Staff | None"] = relationship(foreign_keys=[substitute_staff_id])
    subject: Mapped["Subject"] = relationship()
    room: Mapped["Room"] = relationship()
    approved_by_user: Mapped["User | None"] = relationship(foreign_keys=[approved_by_user_id])
    history: Mapped[list["SubstituteAssignmentHistory"]] = relationship(
        back_populates="assignment",
        cascade="all, delete-orphan",
        order_by="SubstituteAssignmentHistory.created_at.desc()",
    )


class SubstituteAssignmentHistory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "substitute_assignment_history"

    substitute_assignment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("substitute_assignments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    affected_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leave_affected_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    assignment: Mapped["SubstituteAssignment"] = relationship(back_populates="history")
    actor_user: Mapped["User | None"] = relationship(foreign_keys=[actor_user_id])


class Notification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "notifications"

    recipient_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    notification_type: Mapped[NotificationType] = mapped_column(
        Enum(NotificationType, name="notification_type_enum"),
        index=True,
        nullable=False,
    )
    category: Mapped[str] = mapped_column(
        String(40), default="GENERAL", server_default="GENERAL", index=True, nullable=False
    )
    priority: Mapped[str] = mapped_column(
        String(20), default="NORMAL", server_default="NORMAL", nullable=False
    )
    related_entity_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    related_entity_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    related_leave_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("leave_applications.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    related_session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("timetable_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    action_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(
        String(200), unique=True, nullable=False
    )
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    recipient: Mapped["User"] = relationship(foreign_keys=[recipient_user_id])
