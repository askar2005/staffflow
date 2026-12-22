import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.department import Department
    from app.models.subject import Subject
    from app.models.user import User


class EmploymentStatus(str, enum.Enum):
    PERMANENT = "PERMANENT"
    CONTRACT = "CONTRACT"
    VISITING = "VISITING"
    ON_PROBATION = "ON_PROBATION"


class Staff(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "staff"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        unique=True,
        index=True,
        nullable=False,
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    staff_id: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    designation: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    employment_status: Mapped[EmploymentStatus] = mapped_column(
        Enum(EmploymentStatus, name="employment_status_enum"),
        index=True,
        nullable=False,
    )
    max_weekly_workload: Mapped[int] = mapped_column(Integer, nullable=False, default=18)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    user: Mapped["User"] = relationship(
        back_populates="staff_profile",
        foreign_keys=[user_id],
    )
    department: Mapped["Department"] = relationship(back_populates="staff_members")
    qualifications: Mapped[list["StaffQualification"]] = relationship(
        back_populates="staff",
        cascade="all, delete-orphan",
        order_by="StaffQualification.is_primary.desc()",
    )
    subject_eligibilities: Mapped[list["StaffSubjectEligibility"]] = relationship(
        back_populates="staff",
        cascade="all, delete-orphan",
        order_by="StaffSubjectEligibility.subject_code",
    )
    workload_config: Mapped["StaffWorkloadConfiguration | None"] = relationship(
        back_populates="staff",
        uselist=False,
        cascade="all, delete-orphan",
    )


class StaffQualification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "staff_qualifications"

    staff_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    qualification: Mapped[str] = mapped_column(String(120), nullable=False)
    degree: Mapped[str | None] = mapped_column(String(120), nullable=True)
    specialization: Mapped[str] = mapped_column(String(150), nullable=False)
    institution: Mapped[str | None] = mapped_column(String(200), nullable=True)
    year_of_passing: Mapped[int | None] = mapped_column(Integer, nullable=True)
    certification: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    staff: Mapped["Staff"] = relationship(back_populates="qualifications")


class StaffSubjectEligibility(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "staff_subject_eligibility"
    __table_args__ = (
        UniqueConstraint("staff_id", "subject_code", name="uq_staff_subject_eligibility_code"),
        UniqueConstraint("staff_id", "subject_id", name="uq_staff_subject_eligibility_subject"),
    )

    staff_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("subjects.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    subject_code: Mapped[str] = mapped_column(String(30), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(150), nullable=False)
    semester_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    eligibility_status: Mapped[str] = mapped_column(
        String(30), default="ELIGIBLE", index=True, nullable=False
    )
    qualification_basis: Mapped[str | None] = mapped_column(String(200), nullable=True)
    hod_verified: Mapped[bool] = mapped_column(
        Boolean, default=False, index=True, nullable=False
    )
    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    staff: Mapped["Staff"] = relationship(back_populates="subject_eligibilities")
    subject: Mapped["Subject | None"] = relationship(back_populates="staff_eligibilities")
    verified_by_user: Mapped["User | None"] = relationship(foreign_keys=[verified_by_user_id])


class StaffWorkloadConfiguration(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "staff_workload_configurations"
    __table_args__ = (
        CheckConstraint("max_weekly_hours > 0", name="workload_max_hours_positive"),
        CheckConstraint(
            "min_weekly_hours IS NULL OR min_weekly_hours >= 0",
            name="workload_min_hours_non_neg",
        ),
        CheckConstraint(
            "min_weekly_hours IS NULL OR min_weekly_hours <= max_weekly_hours",
            name="workload_min_le_max",
        ),
        CheckConstraint(
            "max_consecutive_periods IS NULL OR max_consecutive_periods >= 1",
            name="workload_max_consec_positive",
        ),
    )

    staff_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    max_weekly_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=18)
    min_weekly_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_consecutive_periods: Mapped[int | None] = mapped_column(Integer, nullable=True)
    preferred_working_days: Mapped[list[int] | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    staff: Mapped["Staff"] = relationship(back_populates="workload_config")
