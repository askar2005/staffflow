import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StaffQualificationCreate(BaseModel):
    qualification: str = Field(..., min_length=2, max_length=120)
    degree: str | None = Field(default=None, max_length=120)
    specialization: str = Field(..., min_length=2, max_length=150)
    institution: str | None = Field(default=None, max_length=200)
    year_of_passing: int | None = Field(default=None, ge=1950, le=2100)
    certification: str | None = Field(default=None, max_length=200)
    is_primary: bool = False


class StaffQualificationUpdate(BaseModel):
    qualification: str | None = Field(default=None, min_length=2, max_length=120)
    degree: str | None = Field(default=None, max_length=120)
    specialization: str | None = Field(default=None, min_length=2, max_length=150)
    institution: str | None = Field(default=None, max_length=200)
    year_of_passing: int | None = Field(default=None, ge=1950, le=2100)
    certification: str | None = Field(default=None, max_length=200)
    is_primary: bool | None = None


class StaffQualificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    staff_id: uuid.UUID
    qualification: str
    degree: str | None = None
    specialization: str
    institution: str | None = None
    year_of_passing: int | None = None
    certification: str | None = None
    is_primary: bool
    created_at: datetime
    updated_at: datetime


class StaffEligibilityCreate(BaseModel):
    staff_id: uuid.UUID
    subject_id: uuid.UUID
    eligibility_status: str = Field(default="ELIGIBLE", pattern="^(ELIGIBLE|PROVISIONAL|REVOKED)$")
    qualification_basis: str | None = Field(default=None, max_length=200)
    hod_verified: bool = False


class StaffEligibilityUpdate(BaseModel):
    eligibility_status: str | None = Field(
        default=None, pattern="^(ELIGIBLE|PROVISIONAL|REVOKED)$"
    )
    qualification_basis: str | None = Field(default=None, max_length=200)
    hod_verified: bool | None = None


class StaffEligibilityOut(BaseModel):
    id: uuid.UUID
    staff_id: uuid.UUID
    staff_code: str
    staff_name: str
    staff_department_code: str
    staff_is_active: bool
    subject_id: uuid.UUID | None = None
    subject_code: str
    subject_name: str
    subject_department_code: str | None = None
    subject_is_active: bool = True
    semester_number: int | None = None
    eligibility_status: str
    qualification_basis: str | None = None
    hod_verified: bool
    is_approved_for_timetable: bool
    verified_by_user_id: uuid.UUID | None = None
    verified_by_name: str | None = None
    verified_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class StaffWorkloadConfigUpsert(BaseModel):
    max_weekly_hours: int = Field(..., ge=1, le=50)
    min_weekly_hours: int | None = Field(default=None, ge=0, le=50)
    max_consecutive_periods: int | None = Field(default=None, ge=1, le=8)
    preferred_working_days: list[int] | None = None
    is_active: bool = True

    @field_validator("preferred_working_days")
    @classmethod
    def validate_days(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        cleaned = sorted(set(value))
        if any(day < 1 or day > 6 for day in cleaned):
            raise ValueError("Preferred working days must be between 1 (Monday) and 6 (Saturday).")
        return cleaned

    @model_validator(mode="after")
    def validate_bounds(self) -> "StaffWorkloadConfigUpsert":
        if self.min_weekly_hours is not None and self.min_weekly_hours > self.max_weekly_hours:
            raise ValueError("min_weekly_hours cannot exceed max_weekly_hours.")
        return self


class StaffWorkloadConfigOut(BaseModel):
    id: uuid.UUID | None = None
    staff_id: uuid.UUID
    staff_code: str
    staff_name: str
    max_weekly_hours: int
    min_weekly_hours: int | None = None
    max_consecutive_periods: int | None = None
    preferred_working_days: list[int] | None = None
    is_active: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None
