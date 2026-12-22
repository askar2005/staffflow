import enum
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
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
from app.models.room import RoomType

if TYPE_CHECKING:
    from app.models.academic_year import AcademicYear, Semester
    from app.models.department import Department
    from app.models.staff import StaffSubjectEligibility


class SubjectType(str, enum.Enum):
    THEORY = "THEORY"
    PRACTICAL = "PRACTICAL"
    INTEGRATED = "INTEGRATED"


class Subject(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "subjects"
    __table_args__ = (
        UniqueConstraint(
            "department_id",
            "academic_year_id",
            "semester_id",
            "code",
            name="uq_subjects_context_code",
        ),
        CheckConstraint("year_of_study >= 1 AND year_of_study <= 6", name="subject_year_range"),
        CheckConstraint("weekly_theory_hours >= 0", name="subject_theory_hours_non_neg"),
        CheckConstraint("weekly_practical_hours >= 0", name="subject_practical_hours_non_neg"),
        CheckConstraint("total_weekly_hours > 0", name="subject_total_weekly_positive"),
        CheckConstraint("total_semester_hours > 0", name="subject_total_sem_positive"),
        CheckConstraint("credits > 0", name="subject_credits_positive"),
    )

    department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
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
    year_of_study: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    subject_type: Mapped[SubjectType] = mapped_column(
        Enum(SubjectType, name="subject_type_enum"),
        index=True,
        nullable=False,
    )
    weekly_theory_hours: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    weekly_practical_hours: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_weekly_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    total_semester_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    credits: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)
    required_room_type: Mapped[RoomType] = mapped_column(
        Enum(RoomType, name="room_type_enum", create_type=False),
        default=RoomType.CLASSROOM,
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    department: Mapped["Department"] = relationship()
    academic_year: Mapped["AcademicYear"] = relationship(back_populates="subjects")
    semester: Mapped["Semester"] = relationship(back_populates="subjects")
    lab_configuration: Mapped["SubjectLabConfiguration | None"] = relationship(
        back_populates="subject",
        uselist=False,
        cascade="all, delete-orphan",
    )
    staff_eligibilities: Mapped[list["StaffSubjectEligibility"]] = relationship(
        back_populates="subject",
        passive_deletes=True,
    )


class SubjectLabConfiguration(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "subject_lab_configurations"
    __table_args__ = (
        CheckConstraint("lab_duration_minutes > 0", name="lab_duration_positive"),
        CheckConstraint("consecutive_periods >= 1", name="lab_consecutive_periods_min_1"),
        CheckConstraint("required_lab_capacity > 0", name="lab_required_capacity_positive"),
        CheckConstraint("batch_count >= 1", name="lab_batch_count_positive"),
    )

    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    lab_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    consecutive_periods: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    required_lab_type: Mapped[RoomType] = mapped_column(
        Enum(RoomType, name="room_type_enum", create_type=False),
        default=RoomType.COMPUTER_LAB,
        nullable=False,
    )
    required_lab_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    batch_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    allow_combined_sections: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    min_combined_sections: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_combined_sections: Mapped[int | None] = mapped_column(Integer, nullable=True)

    subject: Mapped["Subject"] = relationship(back_populates="lab_configuration")
