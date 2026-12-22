import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.schedule_config import WorkingDay
    from app.models.section import Section
    from app.models.student import Student
    from app.models.subject import Subject


class AcademicYear(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "academic_years"

    name: Mapped[str] = mapped_column(String(30), unique=True, index=True, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)

    semesters: Mapped[list["Semester"]] = relationship(
        back_populates="academic_year",
        order_by="Semester.number",
        passive_deletes=True,
    )
    students: Mapped[list["Student"]] = relationship(
        back_populates="academic_year",
        passive_deletes=True,
    )
    sections: Mapped[list["Section"]] = relationship(
        back_populates="academic_year",
        passive_deletes=True,
    )
    subjects: Mapped[list["Subject"]] = relationship(
        back_populates="academic_year",
        passive_deletes=True,
    )
    working_days: Mapped[list["WorkingDay"]] = relationship(
        back_populates="academic_year",
        passive_deletes=True,
    )


class Semester(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "semesters"
    __table_args__ = (
        UniqueConstraint("academic_year_id", "number", name="uq_semesters_academic_year_number"),
    )

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)

    academic_year: Mapped["AcademicYear"] = relationship(back_populates="semesters")
    students: Mapped[list["Student"]] = relationship(
        back_populates="semester",
        passive_deletes=True,
    )
    sections: Mapped[list["Section"]] = relationship(
        back_populates="semester",
        passive_deletes=True,
    )
    subjects: Mapped[list["Subject"]] = relationship(
        back_populates="semester",
        passive_deletes=True,
    )
