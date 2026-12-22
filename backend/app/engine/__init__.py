from app.engine.bipartite_matcher import (
    check_room_capacity_matching,
    check_staff_capacity_matching,
)
from app.engine.conflict_graph import ConflictGraph
from app.engine.csp_solver import TimetableCSPSolver
from app.engine.leavesub_engine import (
    AffectedClassTask,
    CandidateStaffSnapshot,
    LeaveSubRecommendationEngine,
    RankedSubstituteCandidate,
    RejectedCandidateReason,
    SessionRecommendationBundle,
)
from app.engine.scoring import evaluate_timetable_score
from app.engine.types import (
    AlgorithmMetrics,
    AssignedSession,
    BreakSpec,
    ConflictDetail,
    DayScheduleSpec,
    InfeasibilityIssue,
    LockedSessionSpec,
    PeriodSpec,
    RoomSpec,
    SchedulingProblem,
    ScoreBreakdown,
    SectionSpec,
    SolverConfig,
    SolverResult,
    StaffSpec,
    SubjectSpec,
)
from app.engine.validator import validate_timetable_allocations

__all__ = [
    "TimetableCSPSolver",
    "ConflictGraph",
    "check_staff_capacity_matching",
    "check_room_capacity_matching",
    "evaluate_timetable_score",
    "validate_timetable_allocations",
    "SchedulingProblem",
    "SolverConfig",
    "SolverResult",
    "DayScheduleSpec",
    "PeriodSpec",
    "BreakSpec",
    "SectionSpec",
    "SubjectSpec",
    "StaffSpec",
    "RoomSpec",
    "LockedSessionSpec",
    "AssignedSession",
    "AlgorithmMetrics",
    "ScoreBreakdown",
    "InfeasibilityIssue",
    "ConflictDetail",
    "LeaveSubRecommendationEngine",
    "AffectedClassTask",
    "CandidateStaffSnapshot",
    "RankedSubstituteCandidate",
    "RejectedCandidateReason",
    "SessionRecommendationBundle",
]
