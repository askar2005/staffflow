import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.staff import EmploymentStatus
from app.models.user import UserRole


class PublicDepartmentOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str


class StudentAcademicPreviewResponse(BaseModel):
    course_duration_years: int
    current_year: int
    admission_year: int
    graduation_year: int
    batch_academic_year: str
    academic_year_id: uuid.UUID
    academic_year_name: str
    semester_id: uuid.UUID
    semester_number: int
    semester_name: str


class RegisterRequest(BaseModel):
    role: UserRole
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    department_id: uuid.UUID | None = None
    department_name: str | None = Field(default=None, min_length=2, max_length=150)
    section: str | None = Field(default=None, min_length=1, max_length=10)
    register_number: str | None = Field(default=None, min_length=3, max_length=40)
    current_year: int = Field(default=1, ge=1, le=4)

    @field_validator("register_number")
    @classmethod
    def normalize_register_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if not cleaned:
            return None
        return cleaned

    @model_validator(mode="after")
    def validate_role_fields(self) -> "RegisterRequest":
        if self.department_id is None and not (
            self.department_name and self.department_name.strip()
        ):
            raise ValueError("Department is required.")
        if self.role == UserRole.STUDENT and not (self.section and self.section.strip()):
            raise ValueError("Section is required for student accounts.")
        return self


class RegisterResponse(BaseModel):
    message: str
    user: "UserSummary"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    expected_role: UserRole | None = None


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    last_login_at: datetime | None = None


class QualificationInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    qualification: str
    degree: str | None = None
    specialization: str
    institution: str | None = None
    year_of_passing: int | None = None
    certification: str | None = None
    is_primary: bool


class SubjectEligibilityInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subject_id: uuid.UUID | None = None
    subject_code: str
    subject_name: str
    semester_number: int | None = None
    eligibility_status: str = "ELIGIBLE"
    hod_verified: bool = False


class StaffProfileSummary(BaseModel):
    id: uuid.UUID
    staff_id: str
    department_id: uuid.UUID
    department_code: str
    department_name: str
    full_name: str
    email: EmailStr
    phone: str
    designation: str
    employment_status: EmploymentStatus
    max_weekly_workload: int
    is_active: bool
    qualifications: list[QualificationInfo]
    subject_eligibilities: list[SubjectEligibilityInfo]


class StudentProfileSummary(BaseModel):
    id: uuid.UUID
    register_number: str
    department_id: uuid.UUID
    department_code: str
    department_name: str
    academic_year_id: uuid.UUID
    academic_year_name: str
    semester_id: uuid.UUID
    semester_number: int
    semester_name: str
    full_name: str
    email: EmailStr
    phone: str
    current_year: int
    section: str
    admission_year: int
    graduation_year: int
    batch_academic_year: str
    is_active: bool


class AuthenticatedUserResponse(BaseModel):
    user: UserSummary
    staff_profile: StaffProfileSummary | None = None
    student_profile: StudentProfileSummary | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserSummary
