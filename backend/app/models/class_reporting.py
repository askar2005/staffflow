import enum
import uuid
from datetime import date, datetime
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
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.academic_year import AcademicYear, Semester
    from app.models.department import Department
    from app.models.room import Room
    from app.models.section import Section
    from app.models.staff import Staff
    from app.models.student import Student
    from app.models.subject import Subject
    from app.models.timetable import Timetable, TimetableSession
    from app.models.user import User


class ReportStatus(str, enum.Enum):
    SUBMITTED = "SUBMITTED"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    UNDER_INVESTIGATION = "UNDER_INVESTIGATION"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"
    REOPENED = "REOPENED"


class IncidentStatus(str, enum.Enum):
    OPEN = "OPEN"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    UNDER_INVESTIGATION = "UNDER_INVESTIGATION"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"
    REOPENED = "REOPENED"


class ReportPriority(str, enum.Enum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    URGENT = "URGENT"


class ResolutionCategory(str, enum.Enum):
    CLASS_RESCHEDULED = "CLASS_RESCHEDULED"
    SUBSTITUTE_ARRANGED = "SUBSTITUTE_ARRANGED"
    CLASS_CONDUCTED_LATER = "CLASS_CONDUCTED_LATER"
    CLASS_CANCELLED_OFFICIALLY = "CLASS_CANCELLED_OFFICIALLY"
    FACULTY_EXPLANATION_ACCEPTED = "FACULTY_EXPLANATION_ACCEPTED"
    TIMETABLE_CORRECTED = "TIMETABLE_CORRECTED"
    ADMINISTRATIVE_FOLLOWUP_REQUIRED = "ADMINISTRATIVE_FOLLOWUP_REQUIRED"
    NO_ISSUE_FOUND = "NO_ISSUE_FOUND"
    OTHER = "OTHER"


class ReportCategoryConfig(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configurable report categories (seeded with 9 standard Phase 6 categories)."""

    __tablename__ = "report_category_configs"

    code: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    requires_session: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)


class SessionIncident(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Groups multiple student reports for the same logical session, date, and category."""

    __tablename__ = "session_incidents"
    __table_args__ = (
        Index("ix_incident_dept_status_date", "department_id", "status", "report_date"),
    )

    incident_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    dedup_key: Mapped[str] = mapped_column(String(220), unique=True, index=True, nullable=False)

    department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    academic_year_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("academic_years.id", ondelete="SET NULL"),
        nullable=True,
    )
    semester_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("semesters.id", ondelete="SET NULL"),
        nullable=True,
    )
    section_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("sections.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    timetable_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("timetables.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    timetable_session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("timetable_sessions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    report_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    day_of_week: Mapped[int | None] = mapped_column(Integer, nullable=True)
    start_period_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_periods: Mapped[int | None] = mapped_column(Integer, nullable=True)

    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("subjects.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    subject_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    subject_name: Mapped[str | None] = mapped_column(String(160), nullable=True)

    original_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    original_staff_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    effective_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    effective_staff_name: Mapped[str | None] = mapped_column(String(150), nullable=True)

    room_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="SET NULL"),
        nullable=True,
    )
    room_code: Mapped[str | None] = mapped_column(String(40), nullable=True)

    is_combined_lab: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    participating_section_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    participating_section_names: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    primary_category_code: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    primary_category_name: Mapped[str] = mapped_column(String(120), nullable=False)

    report_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    first_report_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    latest_report_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    priority: Mapped[ReportPriority] = mapped_column(
        Enum(ReportPriority, name="report_priority_enum"),
        default=ReportPriority.NORMAL,
        index=True,
        nullable=False,
    )
    status: Mapped[IncidentStatus] = mapped_column(
        Enum(IncidentStatus, name="incident_status_enum"),
        default=IncidentStatus.PENDING_VERIFICATION,
        index=True,
        nullable=False,
    )

    assigned_reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_shared_with_faculty: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    shared_with_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff.id", ondelete="SET NULL"),
        nullable=True,
    )

    public_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_category: Mapped[ResolutionCategory | None] = mapped_column(
        Enum(ResolutionCategory, name="resolution_category_enum"),
        nullable=True,
    )
    resolution_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    department: Mapped["Department"] = relationship(foreign_keys=[department_id])
    assigned_reviewer: Mapped["User | None"] = relationship(foreign_keys=[assigned_reviewer_user_id])
    resolved_by_user: Mapped["User | None"] = relationship(foreign_keys=[resolved_by_user_id])
    reports: Mapped[list["ClassIssueReport"]] = relationship(
        back_populates="incident",
        order_by="ClassIssueReport.submitted_at.asc()",
    )
    review_notes: Mapped[list["ComplaintReviewNote"]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        order_by="ComplaintReviewNote.created_at.desc()",
    )
    history_events: Mapped[list["ComplaintHistoryEvent"]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        order_by="ComplaintHistoryEvent.created_at.desc()",
    )


class ClassIssueReport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual student class issue report with immutable timetable context snapshot."""

    __tablename__ = "class_issue_reports"
    __table_args__ = (
        Index("ix_report_dept_status_date", "department_id", "status", "report_date"),
        Index("ix_report_student_submitted", "student_id", "submitted_at"),
    )

    report_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("session_incidents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    duplicate_guard_key: Mapped[str | None] = mapped_column(
        String(240), unique=True, index=True, nullable=True
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    submitted_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        nullable=False,
    )
    semester_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("semesters.id", ondelete="RESTRICT"),
        nullable=False,
    )
    section_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("sections.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    year_of_study: Mapped[int] = mapped_column(Integer, nullable=False)
    section_name: Mapped[str] = mapped_column(String(40), nullable=False)
    report_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)

    # Immutable timetable & effective assignment snapshot at submission time
    is_general_issue: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    timetable_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("timetables.id", ondelete="SET NULL"),
        nullable=True,
    )
    timetable_version_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    timetable_session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("timetable_sessions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    substitute_assignment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("substitute_assignments.id", ondelete="SET NULL"),
        nullable=True,
    )
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("subjects.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    subject_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    subject_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    session_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_combined_lab: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    day_of_week: Mapped[int | None] = mapped_column(Integer, nullable=True)
    day_name: Mapped[str | None] = mapped_column(String(20), nullable=True)
    start_period_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_periods: Mapped[int | None] = mapped_column(Integer, nullable=True)
    scheduled_start_time: Mapped[str | None] = mapped_column(String(16), nullable=True)
    scheduled_end_time: Mapped[str | None] = mapped_column(String(16), nullable=True)
    original_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    original_staff_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    effective_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    effective_staff_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    substitution_status_snapshot: Mapped[str | None] = mapped_column(String(40), nullable=True)
    room_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="SET NULL"),
        nullable=True,
    )
    room_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    room_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    timetable_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    # Report content & lifecycle
    category_code: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    category_name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    additional_student_info: Mapped[str | None] = mapped_column(Text, nullable=True)
    info_requested_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    info_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    status: Mapped[ReportStatus] = mapped_column(
        Enum(ReportStatus, name="report_status_enum"),
        default=ReportStatus.SUBMITTED,
        index=True,
        nullable=False,
    )
    priority: Mapped[ReportPriority] = mapped_column(
        Enum(ReportPriority, name="report_priority_enum", create_type=False),
        default=ReportPriority.NORMAL,
        index=True,
        nullable=False,
    )

    assigned_reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_shared_with_faculty: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    shared_with_staff_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    shared_with_faculty_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    public_hod_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    resolution_category: Mapped[ResolutionCategory | None] = mapped_column(
        Enum(ResolutionCategory, name="resolution_category_enum", create_type=False),
        nullable=True,
    )
    resolution_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    closed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    incident: Mapped["SessionIncident | None"] = relationship(back_populates="reports")
    student: Mapped["Student"] = relationship(foreign_keys=[student_id])
    submitted_by_user: Mapped["User"] = relationship(foreign_keys=[submitted_by_user_id])
    department: Mapped["Department"] = relationship(foreign_keys=[department_id])
    academic_year: Mapped["AcademicYear"] = relationship(foreign_keys=[academic_year_id])
    semester: Mapped["Semester"] = relationship(foreign_keys=[semester_id])
    section: Mapped["Section | None"] = relationship(foreign_keys=[section_id])
    assigned_reviewer: Mapped["User | None"] = relationship(foreign_keys=[assigned_reviewer_user_id])
    shared_with_staff: Mapped["Staff | None"] = relationship(foreign_keys=[shared_with_staff_id])
    verified_by_user: Mapped["User | None"] = relationship(foreign_keys=[verified_by_user_id])
    resolved_by_user: Mapped["User | None"] = relationship(foreign_keys=[resolved_by_user_id])
    attachments: Mapped[list["ComplaintAttachment"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="ComplaintAttachment.created_at.asc()",
    )
    review_notes: Mapped[list["ComplaintReviewNote"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="ComplaintReviewNote.created_at.desc()",
    )
    faculty_responses: Mapped[list["ComplaintFacultyResponse"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="ComplaintFacultyResponse.submitted_at.desc()",
    )
    history_events: Mapped[list["ComplaintHistoryEvent"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="ComplaintHistoryEvent.created_at.desc()",
    )


class ComplaintFacultyResponse(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Formal faculty clarification response to a shared student report."""

    __tablename__ = "complaint_faculty_responses"

    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("class_issue_reports.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("session_incidents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    staff_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    report: Mapped["ClassIssueReport"] = relationship(back_populates="faculty_responses")
    staff: Mapped["Staff"] = relationship(foreign_keys=[staff_id])
    user: Mapped["User"] = relationship(foreign_keys=[user_id])
    attachments: Mapped[list["ComplaintAttachment"]] = relationship(back_populates="response")


class ComplaintAttachment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Evidence attachments uploaded by student or faculty."""

    __tablename__ = "complaint_attachments"

    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("class_issue_reports.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    response_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("complaint_faculty_responses.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    uploader_role: Mapped[str] = mapped_column(String(20), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    is_internal_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    report: Mapped["ClassIssueReport"] = relationship(back_populates="attachments")
    response: Mapped["ComplaintFacultyResponse | None"] = relationship(back_populates="attachments")
    uploaded_by_user: Mapped["User"] = relationship(foreign_keys=[uploaded_by_user_id])


class ComplaintReviewNote(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Confidential internal HOD/reviewer investigation notes."""

    __tablename__ = "complaint_review_notes"

    report_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("class_issue_reports.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("session_incidents.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    author_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    note: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    report: Mapped["ClassIssueReport | None"] = relationship(back_populates="review_notes")
    incident: Mapped["SessionIncident | None"] = relationship(back_populates="review_notes")
    author_user: Mapped["User"] = relationship(foreign_keys=[author_user_id])


class ComplaintHistoryEvent(UUIDPrimaryKeyMixin, Base):
    """Immutable chronological audit trail for every report and incident."""

    __tablename__ = "complaint_history_events"

    report_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("class_issue_reports.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("session_incidents.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    actor_role: Mapped[str | None] = mapped_column(String(20), nullable=True)
    reason_or_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
        nullable=False,
    )

    report: Mapped["ClassIssueReport | None"] = relationship(back_populates="history_events")
    incident: Mapped["SessionIncident | None"] = relationship(back_populates="history_events")
    actor_user: Mapped["User | None"] = relationship(foreign_keys=[actor_user_id])
