import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.staff import EmploymentStatus
from app.schemas.auth import QualificationInfo, SubjectEligibilityInfo


class QualificationInput(BaseModel):
    qualification: str = Field(..., min_length=2, max_length=120)
    specialization: str = Field(..., min_length=2, max_length=150)
    institution: str | None = Field(default=None, max_length=200)
    year_of_passing: int | None = Field(default=None, ge=1950, le=2100)
    is_primary: bool = True


class SubjectEligibilityInput(BaseModel):
    subject_code: str = Field(..., min_length=2, max_length=30)
    subject_name: str = Field(..., min_length=2, max_length=150)
    semester_number: int | None = Field(default=None, ge=1, le=12)

    @field_validator("subject_code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()


class FacultyCreate(BaseModel):
    staff_id: str = Field(..., min_length=2, max_length=40)
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    department_id: uuid.UUID
    designation: str = Field(..., min_length=2, max_length=100)
    employment_status: EmploymentStatus = EmploymentStatus.PERMANENT
    max_weekly_workload: int = Field(default=18, ge=1, le=45)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    is_active: bool = True
    qualifications: list[QualificationInput] = []
    subject_eligibilities: list[SubjectEligibilityInput] = []

    @field_validator("staff_id")
    @classmethod
    def normalize_staff_id(cls, value: str) -> str:
        return value.strip().upper()


class FacultyUpdate(BaseModel):
    staff_id: str | None = Field(default=None, min_length=2, max_length=40)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=6, max_length=30)
    department_id: uuid.UUID | None = None
    designation: str | None = Field(default=None, min_length=2, max_length=100)
    employment_status: EmploymentStatus | None = None
    max_weekly_workload: int | None = Field(default=None, ge=1, le=45)
    qualifications: list[QualificationInput] | None = None
    subject_eligibilities: list[SubjectEligibilityInput] | None = None

    @field_validator("staff_id")
    @classmethod
    def normalize_staff_id(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None


class StatusToggleRequest(BaseModel):
    is_active: bool


class FacultyListItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    staff_id: str
    full_name: str
    email: EmailStr
    phone: str
    department_id: uuid.UUID
    department_code: str
    department_name: str
    designation: str
    employment_status: EmploymentStatus
    max_weekly_workload: int
    primary_qualification: str | None = None
    primary_specialization: str | None = None
    subject_count: int = 0
    is_active: bool
    created_at: datetime
    updated_at: datetime


class FacultyDetailOut(FacultyListItemOut):
    qualifications: list[QualificationInfo]
    subject_eligibilities: list[SubjectEligibilityInfo]
