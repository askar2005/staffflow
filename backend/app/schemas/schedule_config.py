import uuid
from datetime import time

from pydantic import BaseModel, Field, model_validator

from app.models.schedule_config import BreakType, PeriodType


class PeriodConfigInput(BaseModel):
    period_number: int = Field(..., ge=1, le=20)
    start_time: time
    end_time: time
    duration_minutes: int | None = Field(default=None, ge=1, le=480)
    period_type: PeriodType = PeriodType.TEACHING
    is_active: bool = True

    @model_validator(mode="after")
    def validate_times(self) -> "PeriodConfigInput":
        if self.end_time <= self.start_time:
            raise ValueError(
                f"Period {self.period_number}: end_time must be after start_time."
            )
        computed = int(
            (self.end_time.hour * 60 + self.end_time.minute)
            - (self.start_time.hour * 60 + self.start_time.minute)
        )
        if self.duration_minutes is not None and self.duration_minutes != computed:
            raise ValueError(
                f"Period {self.period_number}: duration_minutes ({self.duration_minutes}) "
                f"does not match start/end time difference ({computed} mins)."
            )
        self.duration_minutes = computed
        return self


class BreakConfigInput(BaseModel):
    name: str = Field(..., min_length=2, max_length=60)
    break_type: BreakType = BreakType.TEA_BREAK
    after_period_number: int = Field(..., ge=1, le=20)
    start_time: time
    end_time: time
    duration_minutes: int | None = Field(default=None, ge=1, le=240)
    is_active: bool = True

    @model_validator(mode="after")
    def validate_times(self) -> "BreakConfigInput":
        if self.end_time <= self.start_time:
            raise ValueError(f"Break '{self.name}': end_time must be after start_time.")
        computed = int(
            (self.end_time.hour * 60 + self.end_time.minute)
            - (self.start_time.hour * 60 + self.start_time.minute)
        )
        if self.duration_minutes is not None and self.duration_minutes != computed:
            raise ValueError(
                f"Break '{self.name}': duration_minutes ({self.duration_minutes}) "
                f"does not match start/end time difference ({computed} mins)."
            )
        self.duration_minutes = computed
        return self


class WorkingDayConfigInput(BaseModel):
    day_of_week: int = Field(..., ge=1, le=6)
    day_name: str = Field(..., min_length=3, max_length=20)
    is_working: bool = True
    periods: list[PeriodConfigInput] = []
    breaks: list[BreakConfigInput] = []


class AcademicConfigSaveRequest(BaseModel):
    academic_year_id: uuid.UUID
    semester_id: uuid.UUID | None = None
    working_days: list[WorkingDayConfigInput] = Field(..., min_length=1, max_length=6)


class PeriodConfigOut(BaseModel):
    id: uuid.UUID | None = None
    period_number: int
    start_time: time
    end_time: time
    duration_minutes: int
    period_type: PeriodType
    is_active: bool


class BreakConfigOut(BaseModel):
    id: uuid.UUID | None = None
    name: str
    break_type: BreakType
    after_period_number: int
    start_time: time
    end_time: time
    duration_minutes: int
    is_active: bool


class WorkingDayConfigOut(BaseModel):
    id: uuid.UUID | None = None
    day_of_week: int
    day_name: str
    is_working: bool
    periods: list[PeriodConfigOut]
    breaks: list[BreakConfigOut]


class AcademicConfigResponse(BaseModel):
    academic_year_id: uuid.UUID
    academic_year_name: str
    semester_id: uuid.UUID | None = None
    semester_name: str | None = None
    is_configured: bool
    working_days: list[WorkingDayConfigOut]


class PreviewSlotOut(BaseModel):
    slot_kind: str  # "PERIOD" or "BREAK"
    label: str
    period_number: int | None = None
    period_type: PeriodType | None = None
    break_type: BreakType | None = None
    start_time: time
    end_time: time
    duration_minutes: int


class WorkingDayPreviewOut(BaseModel):
    day_of_week: int
    day_name: str
    is_working: bool
    teaching_periods: int
    teaching_minutes: int
    teaching_hours: float
    slots: list[PreviewSlotOut]


class AcademicConfigPreviewResponse(BaseModel):
    academic_year_id: uuid.UUID
    academic_year_name: str
    semester_id: uuid.UUID | None = None
    semester_name: str | None = None
    is_configured: bool
    total_working_days: int
    teaching_periods_per_day: int
    total_teaching_hours_per_day: float
    total_weekly_teaching_hours: float
    days: list[WorkingDayPreviewOut]
