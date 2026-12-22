from dataclasses import dataclass, field


@dataclass(frozen=True)
class PeriodSpec:
    period_number: int
    start_time: str
    end_time: str
    duration_minutes: int
    period_type: str  # TEACHING, LAB, ACTIVITY


@dataclass(frozen=True)
class BreakSpec:
    name: str
    break_type: str
    after_period_number: int
    start_time: str
    end_time: str
    duration_minutes: int


@dataclass
class DayScheduleSpec:
    day_of_week: int
    day_name: str
    is_working: bool
    periods: list[PeriodSpec] = field(default_factory=list)
    breaks: list[BreakSpec] = field(default_factory=list)

    @property
    def active_period_numbers(self) -> list[int]:
        return sorted(
            p.period_number
            for p in self.periods
            if p.period_type in ("TEACHING", "LAB")
        )

    @property
    def break_after_periods(self) -> set[int]:
        return {b.after_period_number for b in self.breaks}

    def is_contiguous_block_valid(self, start_period: int, duration: int) -> bool:
        """Verify all periods in [start_period, start_period + duration) exist and do not cross a break."""
        active_set = set(self.active_period_numbers)
        breaks_after = self.break_after_periods
        for offset in range(duration):
            p_num = start_period + offset
            if p_num not in active_set:
                return False
            if offset < duration - 1 and p_num in breaks_after:
                return False
        return True


@dataclass(frozen=True)
class SectionSpec:
    id: str
    department_id: str
    department_code: str
    year_of_study: int
    name: str
    student_strength: int
    max_capacity: int


@dataclass(frozen=True)
class SubjectSpec:
    id: str
    department_id: str
    year_of_study: int
    code: str
    name: str
    subject_type: str  # THEORY, PRACTICAL, INTEGRATED
    weekly_theory_hours: int
    weekly_practical_hours: int
    required_room_type: str
    is_active: bool = True
    consecutive_periods: int = 1
    required_lab_type: str | None = None
    required_lab_capacity: int = 0
    allow_combined_sections: bool = False
    min_combined_sections: int | None = None
    max_combined_sections: int | None = None


@dataclass(frozen=True)
class StaffSpec:
    id: str
    staff_code: str
    full_name: str
    department_id: str
    is_active: bool
    max_weekly_hours: int
    min_weekly_hours: int | None = None
    max_consecutive_periods: int | None = None
    preferred_working_days: tuple[int, ...] = (1, 2, 3, 4, 5, 6)
    verified_subject_ids: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True)
class RoomSpec:
    id: str
    code: str
    name: str
    room_type: str
    capacity: int
    is_active: bool


@dataclass(frozen=True)
class LockedSessionSpec:
    session_id: str
    subject_id: str
    staff_id: str
    room_id: str
    section_ids: tuple[str, ...]
    day_of_week: int
    day_name: str
    start_period_number: int
    duration_periods: int
    session_type: str
    is_combined_lab: bool = False


@dataclass
class SessionVariable:
    """One atomic schedulable session (1 period for Theory, N consecutive periods for Practical)."""

    var_id: str
    subject_id: str
    subject_code: str
    subject_name: str
    session_type: str  # THEORY or PRACTICAL
    section_ids: tuple[str, ...]
    duration_periods: int
    required_room_type: str
    required_capacity: int
    is_combined_lab: bool
    eligible_staff_ids: tuple[str, ...]
    compatible_room_ids: tuple[str, ...]
    occurrence_index: int = 1


@dataclass(frozen=True)
class CandidateSlot:
    day_of_week: int
    day_name: str
    start_period: int
    duration_periods: int
    staff_id: str
    room_id: str

    @property
    def occupied_periods(self) -> tuple[int, ...]:
        return tuple(range(self.start_period, self.start_period + self.duration_periods))


@dataclass(frozen=True)
class AssignedSession:
    var_id: str
    subject_id: str
    staff_id: str
    room_id: str
    section_ids: tuple[str, ...]
    day_of_week: int
    day_name: str
    start_period_number: int
    duration_periods: int
    session_type: str
    is_combined_lab: bool
    is_locked: bool = False


@dataclass
class AlgorithmMetrics:
    nodes_explored: int = 0
    backtracks: int = 0
    constraint_rejections: int = 0
    execution_ms: float = 0.0
    assigned_sessions: int = 0
    total_sessions: int = 0
    locked_sessions_preserved: int = 0


@dataclass
class ScoreBreakdown:
    total_score: float = 0.0
    workload_balance_score: float = 0.0
    faculty_gap_score: float = 0.0
    section_distribution_score: float = 0.0
    resource_utilization_score: float = 0.0


@dataclass
class InfeasibilityIssue:
    code: str
    subject_code: str | None
    section_names: list[str]
    reason: str
    suggestion: str


@dataclass
class ConflictDetail:
    conflict_type: str
    day_of_week: int | None
    day_name: str | None
    period_number: int | None
    subject_code: str | None
    section_names: list[str]
    faculty_name: str | None
    room_code: str | None
    explanation: str
    suggested_correction: str | None = None


@dataclass
class SolverConfig:
    max_nodes: int = 50000
    time_limit_seconds: float = 15.0
    weight_workload_balance: float = 0.30
    weight_faculty_gaps: float = 0.25
    weight_section_distribution: float = 0.25
    weight_resource_utilization: float = 0.20


@dataclass
class SchedulingProblem:
    days: list[DayScheduleSpec]
    sections: list[SectionSpec]
    subjects: list[SubjectSpec]
    staff: list[StaffSpec]
    rooms: list[RoomSpec]
    locked_sessions: list[LockedSessionSpec] = field(default_factory=list)


@dataclass
class SolverResult:
    feasibility_status: str  # FULLY_VALID, VALID_SUBOPTIMAL, INCOMPLETE, INFEASIBLE
    is_valid: bool
    assignments: list[AssignedSession]
    unscheduled_variables: list[SessionVariable]
    metrics: AlgorithmMetrics
    score_breakdown: ScoreBreakdown
    infeasibility_reasons: list[InfeasibilityIssue]
