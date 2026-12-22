import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_AY_PATTERN = re.compile(r"^(\d{4})-(\d{4})$")


def _validate_academic_year_name(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    match = _AY_PATTERN.match(cleaned)
    if not match:
        raise ValueError("Academic year must be in YYYY-YYYY format (e.g. 2026-2027).")
    start_year, end_year = int(match.group(1)), int(match.group(2))
    if end_year != start_year + 1:
        raise ValueError(
            "Academic year end year must be exactly one year greater than start year (e.g. 2026-2027)."
        )
    return cleaned


class SectionCreate(BaseModel):
    department_id: uuid.UUID
    academic_year_id: uuid.UUID | None = None
    academic_year_name: str | None = Field(default=None, min_length=9, max_length=20)
    semester_id: uuid.UUID | None = None
    semester_number: int | None = Field(default=None, ge=1, le=8)
    year_of_study: int = Field(..., ge=1, le=6)
    name: str = Field(..., min_length=1, max_length=20)
    student_strength: int = Field(default=0, ge=0, le=500)
    max_capacity: int = Field(default=60, ge=1, le=500)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("academic_year_name")
    @classmethod
    def validate_ay_name(cls, value: str | None) -> str | None:
        return _validate_academic_year_name(value)

    @model_validator(mode="after")
    def validate_capacity_and_refs(self) -> "SectionCreate":
        if self.student_strength > self.max_capacity:
            raise ValueError("Student strength cannot exceed maximum capacity.")
        if self.academic_year_id is None and not self.academic_year_name:
            raise ValueError("Academic year is required.")
        if self.semester_id is None and self.semester_number is None:
            raise ValueError("Semester is required.")
        return self


class SectionUpdate(BaseModel):
    department_id: uuid.UUID | None = None
    academic_year_id: uuid.UUID | None = None
    academic_year_name: str | None = Field(default=None, min_length=9, max_length=20)
    semester_id: uuid.UUID | None = None
    semester_number: int | None = Field(default=None, ge=1, le=8)
    year_of_study: int | None = Field(default=None, ge=1, le=6)
    name: str | None = Field(default=None, min_length=1, max_length=20)
    student_strength: int | None = Field(default=None, ge=0, le=500)
    max_capacity: int | None = Field(default=None, ge=1, le=500)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None

    @field_validator("academic_year_name")
    @classmethod
    def validate_ay_name(cls, value: str | None) -> str | None:
        return _validate_academic_year_name(value)


class SectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    department_id: uuid.UUID
    department_code: str
    department_name: str
    academic_year_id: uuid.UUID
    academic_year_name: str
    semester_id: uuid.UUID
    semester_number: int
    semester_name: str
    year_of_study: int
    name: str
    student_strength: int
    max_capacity: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
