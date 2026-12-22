import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.timetable import GenerationJobStatus, TimetableStatus


class ReadinessCheckRequest(BaseModel):
    academic_year_id: uuid.UUID
    semester_id: uuid.UUID
    section_ids: list[uuid.UUID] = Field(min_length=1)


class ReadinessIssueOut(BaseModel):
    severity: str  # ERROR, WARNING
    code: str
    message: str
    suggestion: str


class ReadinessCheckOut(BaseModel):
    is_ready: bool
    working_days_count: int
    total_teaching_periods_per_week: int
    sections_count: int
    subjects_count: int
    eligible_staff_count: int
    classrooms_count: int
    labs_count: int
    total_required_periods: int
    issues: list[ReadinessIssueOut]


class TimetableGenerateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    academic_year_id: uuid.UUID
    semester_id: uuid.UUID
    section_ids: list[uuid.UUID] = Field(min_length=1)
    department_id: uuid.UUID | None = None
    source_timetable_id: uuid.UUID | None = None
    preserve_locked_sessions: bool = True
    max_nodes: int = Field(default=50000, ge=100, le=500000)
    time_limit_seconds: float = Field(default=15.0, ge=1.0, le=120.0)
    weight_workload_balance: float = Field(default=0.30, ge=0.0, le=1.0)
    weight_faculty_gaps: float = Field(default=0.25, ge=0.0, le=1.0)
    weight_section_distribution: float = Field(default=0.25, ge=0.0, le=1.0)
    weight_resource_utilization: float = Field(default=0.20, ge=0.0, le=1.0)


class AlgorithmMetricsOut(BaseModel):
    nodes_explored: int = 0
    backtracks: int = 0
    constraint_rejections: int = 0
    execution_ms: float = 0.0
    assigned_sessions: int = 0
    total_sessions: int = 0
    locked_sessions_preserved: int = 0


class ScoreBreakdownOut(BaseModel):
    total_score: float = 0.0
    workload_balance_score: float = 0.0
    faculty_gap_score: float = 0.0
    section_distribution_score: float = 0.0
    resource_utilization_score: float = 0.0


class InfeasibilityIssueOut(BaseModel):
    code: str
    subject_code: str | None = None
    section_names: list[str] = Field(default_factory=list)
    reason: str
    suggestion: str


class GenerationJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    timetable_id: uuid.UUID | None = None
    academic_year_id: uuid.UUID
    semester_id: uuid.UUID
    section_ids: list[str]
    status: GenerationJobStatus
    progress_percent: int
    current_stage: str
    parameters: dict[str, Any]
    result_summary: dict[str, Any] | None = None
    error_message: str | None = None
    cancel_requested: bool
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class SessionSectionRef(BaseModel):
    section_id: uuid.UUID
    section_name: str
    year_of_study: int
    department_code: str
    student_strength: int


class TimetableSessionOut(BaseModel):
    id: uuid.UUID
    timetable_id: uuid.UUID
    subject_id: uuid.UUID
    subject_code: str
    subject_name: str
    subject_type: str
    staff_id: uuid.UUID
    staff_code: str
    staff_name: str
    room_id: uuid.UUID
    room_code: str
    room_name: str
    room_type: str
    room_capacity: int
    day_of_week: int
    day_name: str
    start_period_number: int
    duration_periods: int
    session_type: str
    is_combined_lab: bool
    is_locked: bool
    locked_at: datetime | None = None
    notes: str | None = None
    sections: list[SessionSectionRef] = Field(default_factory=list)


class TimetableSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    academic_year_id: uuid.UUID
    academic_year_name: str | None = None
    semester_id: uuid.UUID
    semester_name: str | None = None
    department_id: uuid.UUID | None = None
    status: TimetableStatus
    current_version_number: int
    is_valid: bool
    feasibility_status: str
    optimization_score: float
    score_breakdown: ScoreBreakdownOut | None = None
    generation_metrics: AlgorithmMetricsOut | None = None
    conflict_count: int
    section_ids: list[str] | None = None
    approved_at: datetime | None = None
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TimetableDetailOut(TimetableSummaryOut):
    sessions: list[TimetableSessionOut] = Field(default_factory=list)


class GridBreakRowOut(BaseModel):
    name: str
    break_type: str
    after_period_number: int
    start_time: str
    end_time: str
    duration_minutes: int


class GridPeriodRowOut(BaseModel):
    period_number: int
    start_time: str
    end_time: str
    duration_minutes: int
    period_type: str
    break_after: GridBreakRowOut | None = None


class GridDayColumnOut(BaseModel):
    day_of_week: int
    day_name: str
    is_working: bool


class TimetableGridResponse(BaseModel):
    timetable_id: uuid.UUID
    timetable_name: str
    timetable_status: TimetableStatus
    entity_type: str  # SECTION, STAFF, ROOM
    entity_id: uuid.UUID
    entity_label: str
    days: list[GridDayColumnOut]
    periods: list[GridPeriodRowOut]
    sessions: list[TimetableSessionOut]
    total_scheduled_hours: int


class StaffWorkloadSummaryOut(BaseModel):
    staff_id: uuid.UUID
    staff_code: str
    staff_name: str
    department_code: str
    assigned_hours: int
    min_weekly_hours: int | None
    max_weekly_hours: int
    free_periods_count: int
    utilization_percent: float
    sessions_count: int


class StaffTimetableViewOut(BaseModel):
    grid: TimetableGridResponse
    workload: StaffWorkloadSummaryOut


class RoomTimetableViewOut(BaseModel):
    grid: TimetableGridResponse
    room_code: str
    room_name: str
    room_type: str
    capacity: int
    utilization_percent: float


class ConflictDetailOut(BaseModel):
    conflict_type: str
    day_of_week: int | None = None
    day_name: str | None = None
    period_number: int | None = None
    subject_code: str | None = None
    section_names: list[str] = Field(default_factory=list)
    faculty_name: str | None = None
    room_code: str | None = None
    explanation: str
    suggested_correction: str | None = None


class ConflictSummaryCount(BaseModel):
    conflict_type: str
    count: int


class ConflictReportOut(BaseModel):
    timetable_id: uuid.UUID
    is_valid: bool
    total_conflicts: int
    by_type: list[ConflictSummaryCount]
    conflicts: list[ConflictDetailOut]


class SessionUpdateRequest(BaseModel):
    day_of_week: int = Field(ge=1, le=6)
    start_period_number: int = Field(ge=1, le=12)
    staff_id: uuid.UUID
    room_id: uuid.UUID
    notes: str | None = Field(default=None, max_length=255)


class SessionSwapRequest(BaseModel):
    session_id_a: uuid.UUID
    session_id_b: uuid.UUID


class AlternativeSlotOut(BaseModel):
    day_of_week: int
    day_name: str
    start_period_number: int
    duration_periods: int
    staff_id: uuid.UUID
    staff_name: str
    room_id: uuid.UUID
    room_code: str
    reason: str


class TimetableVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    timetable_id: uuid.UUID
    version_number: int
    status: TimetableStatus
    change_summary: str
    approved_at: datetime | None = None
    published_at: datetime | None = None
    created_at: datetime
