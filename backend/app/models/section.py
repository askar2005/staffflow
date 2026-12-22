import uuid
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.academic_year import AcademicYear, Semester
    from app.models.department import Department


class Section(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "sections"
    __table_args__ = (
        UniqueConstraint(
            "department_id",
            "academic_year_id",
            "semester_id",
            "year_of_study",
            "name",
            name="uq_sections_context_name",
        ),
        CheckConstraint("year_of_study >= 1 AND year_of_study <= 6", name="year_of_study_range"),
        CheckConstraint("student_strength >= 0", name="student_strength_non_negative"),
        CheckConstraint("max_capacity > 0", name="max_capacity_positive"),
        CheckConstraint("student_strength <= max_capacity", name="strength_within_capacity"),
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
    name: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    student_strength: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    department: Mapped["Department"] = relationship()
    academic_year: Mapped["AcademicYear"] = relationship(back_populates="sections")
    semester: Mapped["Semester"] = relationship(back_populates="sections")
