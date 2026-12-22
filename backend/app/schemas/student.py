import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class StudentCreate(BaseModel):
    register_number: str = Field(..., min_length=3, max_length=40)
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(..., min_length=6, max_length=30)
    department_id: uuid.UUID
    academic_year_id: uuid.UUID
    semester_id: uuid.UUID
    current_year: int = Field(..., ge=1, le=6)
    section: str = Field(..., min_length=1, max_length=10)
    admission_year: int = Field(..., ge=2000, le=2100)
    password: str = Field(..., min_length=8, max_length=128)
    is_active: bool = True

    @field_validator("register_number")
    @classmethod
    def normalize_register_number(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("section")
    @classmethod
    def normalize_section(cls, value: str) -> str:
        return value.strip().upper()


class StudentUpdate(BaseModel):
    register_number: str | None = Field(default=None, min_length=3, max_length=40)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=6, max_length=30)
    department_id: uuid.UUID | None = None
    academic_year_id: uuid.UUID | None = None
    semester_id: uuid.UUID | None = None
    current_year: int | None = Field(default=None, ge=1, le=6)
    section: str | None = Field(default=None, min_length=1, max_length=10)
    admission_year: int | None = Field(default=None, ge=2000, le=2100)

    @field_validator("register_number")
    @classmethod
    def normalize_register_number(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None

    @field_validator("section")
    @classmethod
    def normalize_section(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    register_number: str
    full_name: str
    email: EmailStr
    phone: str
    department_id: uuid.UUID
    department_code: str
    department_name: str
    academic_year_id: uuid.UUID
    academic_year_name: str
    semester_id: uuid.UUID
    semester_number: int
    semester_name: str
    current_year: int
    section: str
    admission_year: int
    graduation_year: int
    batch_academic_year: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class StudentCsvImportRequest(BaseModel):
    csv_content: str = Field(..., min_length=10)
    default_password: str | None = Field(default=None, min_length=8, max_length=128)
    skip_invalid: bool = False


class CsvRowError(BaseModel):
    row_number: int
    register_number: str | None = None
    email: str | None = None
    reason: str


class StudentCsvImportResponse(BaseModel):
    total_rows: int
    imported_count: int
    failed_count: int
    errors: list[CsvRowError]
