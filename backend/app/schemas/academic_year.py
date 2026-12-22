import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SemesterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    academic_year_id: uuid.UUID
    academic_year_name: str | None = None
    number: int
    name: str
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool
    is_current: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None


class SemesterCreate(BaseModel):
    academic_year_id: uuid.UUID
    number: int = Field(..., ge=1, le=12)
    name: str = Field(..., min_length=2, max_length=60)
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool = True
    is_current: bool = False

    @model_validator(mode="after")
    def validate_dates(self) -> "SemesterCreate":
        if (self.start_date is None) != (self.end_date is None):
            raise ValueError("Provide both start_date and end_date, or leave both empty.")
        if self.start_date and self.end_date and self.end_date <= self.start_date:
            raise ValueError("Semester end date must be after start date.")
        return self


class SemesterUpdate(BaseModel):
    number: int | None = Field(default=None, ge=1, le=12)
    name: str | None = Field(default=None, min_length=2, max_length=60)
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None
    is_current: bool | None = None


class AcademicYearCreate(BaseModel):
    name: str = Field(..., min_length=4, max_length=30, examples=["2026-2027"])
    start_date: date
    end_date: date
    is_active: bool = False
    is_current: bool = False
    semester_count: int = Field(default=8, ge=0, le=12)

    @model_validator(mode="after")
    def validate_dates(self) -> "AcademicYearCreate":
        if self.end_date <= self.start_date:
            raise ValueError("End date must be after start date.")
        return self


class AcademicYearUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=4, max_length=30)
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None
    is_current: bool | None = None


class AcademicYearOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    start_date: date
    end_date: date
    is_active: bool
    is_current: bool
    semesters: list[SemesterOut] = []
    created_at: datetime
    updated_at: datetime
