import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.room import RoomType
from app.models.subject import SubjectType


class SubjectLabConfigInput(BaseModel):
    lab_duration_minutes: int = Field(default=100, ge=30, le=360)
    consecutive_periods: int = Field(default=2, ge=1, le=6)
    required_lab_type: RoomType = RoomType.COMPUTER_LAB
    required_lab_capacity: int = Field(default=30, ge=1, le=500)
    batch_count: int = Field(default=1, ge=1, le=10)
    allow_combined_sections: bool = False
    min_combined_sections: int | None = Field(default=None, ge=2, le=10)
    max_combined_sections: int | None = Field(default=None, ge=2, le=10)

    @model_validator(mode="after")
    def validate_lab_rules(self) -> "SubjectLabConfigInput":
        if self.required_lab_type == RoomType.CLASSROOM:
            raise ValueError("Laboratory configuration cannot use CLASSROOM as lab type.")
        if self.allow_combined_sections:
            min_sec = self.min_combined_sections or 2
            max_sec = self.max_combined_sections or min_sec
            if min_sec < 2:
                raise ValueError("Combined lab sessions must support at least 2 sections.")
            if max_sec < min_sec:
                raise ValueError(
                    "max_combined_sections must be greater than or equal to min_combined_sections."
                )
            self.min_combined_sections = min_sec
            self.max_combined_sections = max_sec
        else:
            self.min_combined_sections = None
            self.max_combined_sections = None
        return self


class SubjectLabConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lab_duration_minutes: int
    consecutive_periods: int
    required_lab_type: RoomType
    required_lab_capacity: int
    batch_count: int
    allow_combined_sections: bool
    min_combined_sections: int | None = None
    max_combined_sections: int | None = None


class SubjectCreate(BaseModel):
    department_id: uuid.UUID
    academic_year_id: uuid.UUID
    semester_id: uuid.UUID
    year_of_study: int = Field(..., ge=1, le=6)
    code: str = Field(..., min_length=2, max_length=30)
    name: str = Field(..., min_length=2, max_length=150)
    subject_type: SubjectType
    weekly_theory_hours: int = Field(default=0, ge=0, le=30)
    weekly_practical_hours: int = Field(default=0, ge=0, le=30)
    total_semester_hours: int = Field(..., ge=1, le=500)
    credits: float = Field(default=3.0, gt=0, le=20)
    required_room_type: RoomType = RoomType.CLASSROOM
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool = True
    lab_configuration: SubjectLabConfigInput | None = None

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()

    @model_validator(mode="after")
    def validate_subject_type_rules(self) -> "SubjectCreate":
        if self.subject_type == SubjectType.THEORY:
            if self.weekly_theory_hours <= 0:
                raise ValueError("Theory subjects must have weekly_theory_hours > 0.")
            if self.weekly_practical_hours != 0:
                raise ValueError("Theory subjects must have weekly_practical_hours equal to 0.")
        elif self.subject_type == SubjectType.PRACTICAL:
            if self.weekly_practical_hours <= 0:
                raise ValueError("Practical subjects must have weekly_practical_hours > 0.")
            if self.required_room_type == RoomType.CLASSROOM:
                raise ValueError("Practical subjects must specify a laboratory room type.")
            if self.lab_configuration is None:
                raise ValueError("Practical subjects require a lab configuration.")
        elif self.subject_type == SubjectType.INTEGRATED:
            if self.weekly_theory_hours <= 0 or self.weekly_practical_hours <= 0:
                raise ValueError(
                    "Integrated subjects must configure both weekly_theory_hours > 0 and weekly_practical_hours > 0."
                )
            if self.lab_configuration is None:
                raise ValueError("Integrated subjects require a lab configuration.")
        return self


class SubjectUpdate(BaseModel):
    department_id: uuid.UUID | None = None
    academic_year_id: uuid.UUID | None = None
    semester_id: uuid.UUID | None = None
    year_of_study: int | None = Field(default=None, ge=1, le=6)
    code: str | None = Field(default=None, min_length=2, max_length=30)
    name: str | None = Field(default=None, min_length=2, max_length=150)
    subject_type: SubjectType | None = None
    weekly_theory_hours: int | None = Field(default=None, ge=0, le=30)
    weekly_practical_hours: int | None = Field(default=None, ge=0, le=30)
    total_semester_hours: int | None = Field(default=None, ge=1, le=500)
    credits: float | None = Field(default=None, gt=0, le=20)
    required_room_type: RoomType | None = None
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None
    lab_configuration: SubjectLabConfigInput | None = None

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None


class SubjectOut(BaseModel):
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
    code: str
    name: str
    subject_type: SubjectType
    weekly_theory_hours: int
    weekly_practical_hours: int
    total_weekly_hours: int
    total_semester_hours: int
    credits: float
    required_room_type: RoomType
    description: str | None = None
    is_active: bool
    lab_configuration: SubjectLabConfigOut | None = None
    created_at: datetime
    updated_at: datetime
