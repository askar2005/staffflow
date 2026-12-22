import enum
import uuid
from datetime import time
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Integer,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.academic_year import AcademicYear, Semester


class PeriodType(str, enum.Enum):
    TEACHING = "TEACHING"
    LAB = "LAB"
    ACTIVITY = "ACTIVITY"


class BreakType(str, enum.Enum):
    TEA_BREAK = "TEA_BREAK"
    LUNCH_BREAK = "LUNCH_BREAK"
    OTHER = "OTHER"


class WorkingDay(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "working_days"
    __table_args__ = (
        UniqueConstraint(
            "academic_year_id",
            "semester_id",
            "day_of_week",
            name="uq_working_days_scope_day",
        ),
        CheckConstraint("day_of_week >= 1 AND day_of_week <= 6", name="day_of_week_mon_sat"),
    )

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    semester_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("semesters.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    day_name: Mapped[str] = mapped_column(String(20), nullable=False)
    is_working: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    academic_year: Mapped["AcademicYear"] = relationship(back_populates="working_days")
    semester: Mapped["Semester | None"] = relationship()
    periods: Mapped[list["PeriodConfiguration"]] = relationship(
        back_populates="working_day",
        cascade="all, delete-orphan",
        order_by="PeriodConfiguration.period_number",
    )
    breaks: Mapped[list["BreakConfiguration"]] = relationship(
        back_populates="working_day",
        cascade="all, delete-orphan",
        order_by="BreakConfiguration.start_time",
    )


class PeriodConfiguration(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "period_configurations"
    __table_args__ = (
        UniqueConstraint(
            "working_day_id",
            "period_number",
            name="uq_period_configurations_day_number",
        ),
        CheckConstraint("period_number >= 1", name="period_number_positive"),
        CheckConstraint("duration_minutes > 0", name="period_duration_positive"),
        CheckConstraint("end_time > start_time", name="period_end_after_start"),
    )

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    semester_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("semesters.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    working_day_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("working_days.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    period_number: Mapped[int] = mapped_column(Integer, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    period_type: Mapped[PeriodType] = mapped_column(
        Enum(PeriodType, name="period_type_enum"),
        default=PeriodType.TEACHING,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    working_day: Mapped["WorkingDay"] = relationship(back_populates="periods")


class BreakConfiguration(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "break_configurations"
    __table_args__ = (
        CheckConstraint("duration_minutes > 0", name="break_duration_positive"),
        CheckConstraint("end_time > start_time", name="break_end_after_start"),
        CheckConstraint("after_period_number >= 1", name="break_after_period_positive"),
    )

    academic_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("academic_years.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    semester_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("semesters.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    working_day_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("working_days.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    break_type: Mapped[BreakType] = mapped_column(
        Enum(BreakType, name="break_type_enum"),
        default=BreakType.TEA_BREAK,
        nullable=False,
    )
    after_period_number: Mapped[int] = mapped_column(Integer, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    working_day: Mapped["WorkingDay"] = relationship(back_populates="breaks")
