import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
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
    from app.models.academic_year import AcademicYear, Semester
    from app.models.department import Department
    from app.models.room import Room
    from app.models.section import Section
    from app.models.staff import Staff
    from app.models.subject import Subject
    from app.models.user import User


class TimetableStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    GENERATED = "GENERATED"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class GenerationJobStatus(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class Timetable(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "timetables"

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    semester_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("semesters.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    status: Mapped[TimetableStatus] = mapped_column(
        Enum(TimetableStatus, name="timetable_status_enum"),
        default=TimetableStatus.DRAFT,
        index=True,
        nullable=False,
    )
    current_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    feasibility_status: Mapped[str] = mapped_column(
        String(40), default="DRAFT", nullable=False
    )
    optimization_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    score_breakdown: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    generation_metrics: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    conflict_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    section_ids: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)

    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    academic_year: Mapped["AcademicYear"] = relationship()
    semester: Mapped["Semester"] = relationship()
    department: Mapped["Department | None"] = relationship()
    created_by_user: Mapped["User | None"] = relationship(foreign_keys=[created_by_user_id])
    approved_by_user: Mapped["User | None"] = relationship(foreign_keys=[approved_by_user_id])
    published_by_user: Mapped["User | None"] = relationship(
        foreign_keys=[published_by_user_id]
    )
    sessions: Mapped[list["TimetableSession"]] = relationship(
        back_populates="timetable",
        cascade="all, delete-orphan",
        order_by="(TimetableSession.day_of_week, TimetableSession.start_period_number)",
    )
    versions: Mapped[list["TimetableVersion"]] = relationship(
        back_populates="timetable",
        cascade="all, delete-orphan",
        order_by="TimetableVersion.version_number.desc()",
    )


class TimetableSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "timetable_sessions"
    __table_args__ = (
        CheckConstraint("day_of_week >= 1 AND day_of_week <= 6", name="tt_session_day_range"),
        CheckConstraint("start_period_number >= 1", name="tt_session_start_period_pos"),
        CheckConstraint("duration_periods >= 1", name="tt_session_duration_pos"),
    )

    timetable_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timetables.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    staff_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    day_of_week: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    day_name: Mapped[str] = mapped_column(String(20), nullable=False)
    start_period_number: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    duration_periods: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    session_type: Mapped[str] = mapped_column(String(20), nullable=False)
    is_combined_lab: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    locked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)

    timetable: Mapped["Timetable"] = relationship(back_populates="sessions")
    subject: Mapped["Subject"] = relationship()
    staff: Mapped["Staff"] = relationship()
    room: Mapped["Room"] = relationship()
    section_links: Mapped[list["TimetableSessionSection"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )


class TimetableSessionSection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "timetable_session_sections"
    __table_args__ = (
        UniqueConstraint("session_id", "section_id", name="uq_timetable_session_section"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timetable_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    section_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sections.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )

    session: Mapped["TimetableSession"] = relationship(back_populates="section_links")
    section: Mapped["Section"] = relationship()


class TimetableVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "timetable_versions"
    __table_args__ = (
        UniqueConstraint(
            "timetable_id", "version_number", name="uq_timetable_version_number"
        ),
    )

    timetable_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("timetables.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[TimetableStatus] = mapped_column(
        Enum(TimetableStatus, name="timetable_status_enum", create_type=False),
        nullable=False,
    )
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    change_summary: Mapped[str] = mapped_column(String(255), nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    timetable: Mapped["Timetable"] = relationship(back_populates="versions")
    created_by_user: Mapped["User | None"] = relationship(foreign_keys=[created_by_user_id])
    approved_by_user: Mapped["User | None"] = relationship(foreign_keys=[approved_by_user_id])


class TimetableGenerationJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "timetable_generation_jobs"

    timetable_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("timetables.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    semester_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("semesters.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    section_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    status: Mapped[GenerationJobStatus] = mapped_column(
        Enum(GenerationJobStatus, name="generation_job_status_enum"),
        default=GenerationJobStatus.PENDING,
        index=True,
        nullable=False,
    )
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_stage: Mapped[str] = mapped_column(String(120), default="Queued", nullable=False)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    result_summary: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
