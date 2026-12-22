from __future__ import annotations

from app.engine import (
    AssignedSession,
    BreakSpec,
    ConflictGraph,
    DayScheduleSpec,
    LockedSessionSpec,
    PeriodSpec,
    RoomSpec,
    SchedulingProblem,
    SectionSpec,
    SolverConfig,
    StaffSpec,
    SubjectSpec,
    TimetableCSPSolver,
    check_staff_capacity_matching,
    validate_timetable_allocations,
)
from app.engine.types import SessionVariable


def _make_standard_days(working_days: int = 5) -> list[DayScheduleSpec]:
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    periods = [
        PeriodSpec(1, "09:00", "09:50", 50, "TEACHING"),
        PeriodSpec(2, "09:50", "10:40", 50, "TEACHING"),
        PeriodSpec(3, "11:00", "11:50", 50, "TEACHING"),
        PeriodSpec(4, "11:50", "12:40", 50, "TEACHING"),
        PeriodSpec(5, "13:30", "14:20", 50, "TEACHING"),
        PeriodSpec(6, "14:20", "15:10", 50, "TEACHING"),
    ]
    breaks = [
        BreakSpec("Morning Break", "SHORT_BREAK", 2, "10:40", "11:00", 20),
        BreakSpec("Lunch Break", "LUNCH_BREAK", 4, "12:40", "13:30", 50),
    ]
    result: list[DayScheduleSpec] = []
    for idx in range(1, 7):
        result.append(
            DayScheduleSpec(
                day_of_week=idx,
                day_name=day_names[idx - 1],
                is_working=(idx <= working_days),
                periods=periods if idx <= working_days else [],
                breaks=breaks if idx <= working_days else [],
            )
        )
    return result


def test_csp_solver_generates_valid_multi_section_timetable_with_combined_lab() -> None:
    days = _make_standard_days(5)
    sections = [
        SectionSpec("sec-a", "dept-cse", "CSE", 2, "A", 28, 30),
        SectionSpec("sec-b", "dept-cse", "CSE", 2, "B", 29, 30),
    ]
    subjects = [
        SubjectSpec(
            id="sub-ds",
            department_id="dept-cse",
            year_of_study=2,
            code="CS3301",
            name="Data Structures",
            subject_type="THEORY",
            weekly_theory_hours=3,
            weekly_practical_hours=0,
            required_room_type="CLASSROOM",
        ),
        SubjectSpec(
            id="sub-os",
            department_id="dept-cse",
            year_of_study=2,
            code="CS3401",
            name="Operating Systems",
            subject_type="THEORY",
            weekly_theory_hours=3,
            weekly_practical_hours=0,
            required_room_type="CLASSROOM",
        ),
        SubjectSpec(
            id="sub-dslab",
            department_id="dept-cse",
            year_of_study=2,
            code="CS3311",
            name="DS Laboratory",
            subject_type="PRACTICAL",
            weekly_theory_hours=0,
            weekly_practical_hours=2,
            required_room_type="LAB",
            consecutive_periods=2,
            required_lab_type="COMPUTER_LAB",
            required_lab_capacity=60,
            allow_combined_sections=True,
            min_combined_sections=2,
            max_combined_sections=2,
        ),
    ]
    staff = [
        StaffSpec(
            id="st-1",
            staff_code="CSE-01",
            full_name="Dr. Asha",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=14,
            min_weekly_hours=2,
            max_consecutive_periods=3,
            verified_subject_ids=frozenset({"sub-ds", "sub-dslab"}),
        ),
        StaffSpec(
            id="st-2",
            staff_code="CSE-02",
            full_name="Prof. Vikram",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=14,
            min_weekly_hours=2,
            max_consecutive_periods=3,
            verified_subject_ids=frozenset({"sub-os", "sub-dslab"}),
        ),
    ]
    rooms = [
        RoomSpec("rm-101", "CSE-101", "Room 101", "CLASSROOM", 40, True),
        RoomSpec("rm-102", "CSE-102", "Room 102", "CLASSROOM", 40, True),
        RoomSpec("lab-1", "CSE-LAB-1", "Computer Lab 1", "COMPUTER_LAB", 60, True),
    ]

    problem = SchedulingProblem(
        days=days,
        sections=sections,
        subjects=subjects,
        staff=staff,
        rooms=rooms,
    )
    result = TimetableCSPSolver().solve(problem)

    assert result.is_valid is True
    assert result.feasibility_status in ("FULLY_VALID", "VALID_SUBOPTIMAL")
    assert result.metrics.assigned_sessions == result.metrics.total_sessions

    lab_sessions = [s for s in result.assignments if s.subject_id == "sub-dslab"]
    assert len(lab_sessions) == 1  # One combined physical lab session covering both A and B
    assert set(lab_sessions[0].section_ids) == {"sec-a", "sec-b"}
    assert lab_sessions[0].is_combined_lab is True
    assert lab_sessions[0].duration_periods == 2
    assert lab_sessions[0].start_period_number in (1, 3, 5)  # Cannot cross breaks after 2 or 4

    conflicts = validate_timetable_allocations(
        sessions=result.assignments,
        days=days,
        sections=sections,
        subjects=subjects,
        staff_list=staff,
        rooms=rooms,
        check_completeness=True,
    )
    assert conflicts == []


def test_combined_lab_rejects_excess_combined_student_strength() -> None:
    days = _make_standard_days(5)
    sections = [
        SectionSpec("sec-a", "dept-cse", "CSE", 2, "A", 45, 50),
        SectionSpec("sec-b", "dept-cse", "CSE", 2, "B", 45, 50),
    ]
    subjects = [
        SubjectSpec(
            id="sub-lab",
            department_id="dept-cse",
            year_of_study=2,
            code="CS3311",
            name="DS Lab",
            subject_type="PRACTICAL",
            weekly_theory_hours=0,
            weekly_practical_hours=2,
            required_room_type="LAB",
            consecutive_periods=2,
            required_lab_type="COMPUTER_LAB",
            required_lab_capacity=60,
            allow_combined_sections=True,
            min_combined_sections=2,
            max_combined_sections=2,
        ),
    ]
    staff = [
        StaffSpec(
            id="st-1",
            staff_code="CSE-01",
            full_name="Dr. Asha",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=12,
            verified_subject_ids=frozenset({"sub-lab"}),
        )
    ]
    rooms = [RoomSpec("lab-1", "CSE-LAB-1", "Computer Lab 1", "COMPUTER_LAB", 60, True)]

    result = TimetableCSPSolver().solve(
        SchedulingProblem(days=days, sections=sections, subjects=subjects, staff=staff, rooms=rooms)
    )
    assert result.is_valid is False
    assert result.feasibility_status == "INFEASIBLE"
    assert any("COMBINED_LAB" in issue.code for issue in result.infeasibility_reasons)


def test_bipartite_matching_and_solver_reject_insufficient_staff_hours() -> None:
    days = _make_standard_days(5)
    sections = [SectionSpec("sec-a", "dept-cse", "CSE", 2, "A", 40, 60)]
    subjects = [
        SubjectSpec(
            id="sub-1",
            department_id="dept-cse",
            year_of_study=2,
            code="CS3301",
            name="Algorithms",
            subject_type="THEORY",
            weekly_theory_hours=5,
            weekly_practical_hours=0,
            required_room_type="CLASSROOM",
        )
    ]
    staff = [
        StaffSpec(
            id="st-1",
            staff_code="CSE-01",
            full_name="Prof. Rao",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=3,  # Only 3h allowed, 5h needed!
            verified_subject_ids=frozenset({"sub-1"}),
        )
    ]
    rooms = [RoomSpec("rm-101", "CSE-101", "Room 101", "CLASSROOM", 60, True)]

    # Direct Kuhn bipartite matcher check
    vars_list = [
        SessionVariable(
            var_id=f"v{i}",
            subject_id="sub-1",
            subject_code="CS3301",
            subject_name="Algorithms",
            session_type="THEORY",
            section_ids=("sec-a",),
            duration_periods=1,
            required_room_type="CLASSROOM",
            required_capacity=40,
            is_combined_lab=False,
            eligible_staff_ids=("st-1",),
            compatible_room_ids=("rm-101",),
        )
        for i in range(5)
    ]
    ok, reasons = check_staff_capacity_matching(vars_list, {"st-1": staff[0]}, {})
    assert ok is False
    assert len(reasons) == 1

    result = TimetableCSPSolver().solve(
        SchedulingProblem(days=days, sections=sections, subjects=subjects, staff=staff, rooms=rooms)
    )
    assert result.is_valid is False
    assert result.feasibility_status == "INFEASIBLE"


def test_locked_sessions_are_preserved_during_regeneration() -> None:
    days = _make_standard_days(5)
    sections = [SectionSpec("sec-a", "dept-cse", "CSE", 2, "A", 40, 60)]
    subjects = [
        SubjectSpec(
            id="sub-1",
            department_id="dept-cse",
            year_of_study=2,
            code="CS3301",
            name="Algorithms",
            subject_type="THEORY",
            weekly_theory_hours=3,
            weekly_practical_hours=0,
            required_room_type="CLASSROOM",
        )
    ]
    staff = [
        StaffSpec(
            id="st-1",
            staff_code="CSE-01",
            full_name="Prof. Rao",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=12,
            verified_subject_ids=frozenset({"sub-1"}),
        )
    ]
    rooms = [RoomSpec("rm-101", "CSE-101", "Room 101", "CLASSROOM", 60, True)]
    locked = [
        LockedSessionSpec(
            session_id="locked-1",
            subject_id="sub-1",
            staff_id="st-1",
            room_id="rm-101",
            section_ids=("sec-a",),
            day_of_week=3,
            day_name="Wednesday",
            start_period_number=1,
            duration_periods=1,
            session_type="THEORY",
        )
    ]

    result = TimetableCSPSolver().solve(
        SchedulingProblem(
            days=days,
            sections=sections,
            subjects=subjects,
            staff=staff,
            rooms=rooms,
            locked_sessions=locked,
        )
    )
    assert result.is_valid is True
    assert result.metrics.locked_sessions_preserved == 1
    assert len(result.assignments) == 3
    wed_p1 = [
        a for a in result.assignments if a.day_of_week == 3 and a.start_period_number == 1
    ]
    assert len(wed_p1) == 1
    assert wed_p1[0].is_locked is True


def test_search_limit_and_cancellation_return_incomplete() -> None:
    days = _make_standard_days(5)
    sections = [
        SectionSpec("sec-a", "dept-cse", "CSE", 2, "A", 40, 60),
        SectionSpec("sec-b", "dept-cse", "CSE", 2, "B", 40, 60),
    ]
    subjects = [
        SubjectSpec(
            id="sub-1",
            department_id="dept-cse",
            year_of_study=2,
            code="CS3301",
            name="Algorithms",
            subject_type="THEORY",
            weekly_theory_hours=4,
            weekly_practical_hours=0,
            required_room_type="CLASSROOM",
        )
    ]
    staff = [
        StaffSpec(
            id="st-1",
            staff_code="CSE-01",
            full_name="Prof. Rao",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=12,
            verified_subject_ids=frozenset({"sub-1"}),
        )
    ]
    rooms = [
        RoomSpec("rm-101", "CSE-101", "Room 101", "CLASSROOM", 60, True),
        RoomSpec("rm-102", "CSE-102", "Room 102", "CLASSROOM", 60, True),
    ]

    # Node limit too low for 8 sessions -> INCOMPLETE
    limited = TimetableCSPSolver(SolverConfig(max_nodes=2)).solve(
        SchedulingProblem(days=days, sections=sections, subjects=subjects, staff=staff, rooms=rooms)
    )
    assert limited.feasibility_status == "INCOMPLETE"
    assert limited.is_valid is False

    # Cooperative cancellation
    cancelled = TimetableCSPSolver().solve(
        SchedulingProblem(days=days, sections=sections, subjects=subjects, staff=staff, rooms=rooms),
        cancel_check=lambda: True,
    )
    assert cancelled.feasibility_status == "INCOMPLETE"
    assert cancelled.is_valid is False


def test_conflict_graph_and_independent_validator_detect_collisions() -> None:
    vars_list = [
        SessionVariable("v1", "s1", "CS1", "Sub 1", "THEORY", ("sec-a",), 1, "CLASSROOM", 40, False, ("st-1",), ("rm-1",)),
        SessionVariable("v2", "s2", "CS2", "Sub 2", "THEORY", ("sec-a",), 1, "CLASSROOM", 40, False, ("st-2",), ("rm-2",)),
        SessionVariable("v3", "s3", "CS3", "Sub 3", "THEORY", ("sec-b",), 1, "CLASSROOM", 40, False, ("st-1",), ("rm-3",)),
    ]
    graph = ConflictGraph(vars_list)
    assert graph.are_conflicting("v1", "v2") is True  # shared section
    assert graph.are_conflicting("v1", "v3") is True  # shared single eligible staff
    assert graph.are_conflicting("v2", "v3") is False
    assert graph.degree("v1") == 2
    assert graph.greedy_chromatic_lower_bound() >= 2

    days = _make_standard_days(5)
    sections = [
        SectionSpec("sec-a", "dept-cse", "CSE", 2, "A", 55, 60),
        SectionSpec("sec-b", "dept-cse", "CSE", 2, "B", 55, 60),
    ]
    subjects = [
        SubjectSpec(
            id="sub-1",
            department_id="dept-cse",
            year_of_study=2,
            code="CS3301",
            name="Algorithms",
            subject_type="THEORY",
            weekly_theory_hours=1,
            weekly_practical_hours=0,
            required_room_type="CLASSROOM",
        ),
        SubjectSpec(
            id="sub-lab",
            department_id="dept-cse",
            year_of_study=2,
            code="CS3311",
            name="Algo Lab",
            subject_type="PRACTICAL",
            weekly_theory_hours=0,
            weekly_practical_hours=2,
            required_room_type="LAB",
            consecutive_periods=2,
            required_lab_type="COMPUTER_LAB",
            required_lab_capacity=50,
        ),
    ]
    staff = [
        StaffSpec(
            id="st-1",
            staff_code="CSE-01",
            full_name="Prof. Rao",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=1,
            verified_subject_ids=frozenset({"sub-1"}),  # Not verified for sub-lab!
        )
    ]
    rooms = [RoomSpec("rm-101", "CSE-101", "Room 101", "CLASSROOM", 40, True)]  # Cap 40 < 55, also not a LAB

    bad_sessions = [
        AssignedSession("v1", "sub-1", "st-1", "rm-101", ("sec-a",), 1, "Monday", 1, 1, "THEORY", False),
        # Double books st-1, rm-101, and sec-a on Mon P1
        AssignedSession("v3", "sub-1", "st-1", "rm-101", ("sec-a",), 1, "Monday", 1, 1, "THEORY", False),
        # Unverified for sub-lab, room cap < 110, room type mismatch, and crosses break on P2..P3
        AssignedSession("v2", "sub-lab", "st-1", "rm-101", ("sec-a", "sec-b"), 1, "Monday", 2, 2, "PRACTICAL", False),
    ]
    conflicts = validate_timetable_allocations(
        sessions=bad_sessions,
        days=days,
        sections=sections,
        subjects=subjects,
        staff_list=staff,
        rooms=rooms,
        check_completeness=True,
    )
    types_found = {c.conflict_type for c in conflicts}
    assert "BREAK_COLLISION" in types_found
    assert "ELIGIBILITY_VIOLATION" in types_found
    assert "ROOM_TYPE_MISMATCH" in types_found
    assert "ROOM_CAPACITY_VIOLATION" in types_found
    assert "STAFF_WORKLOAD_EXCEEDED" in types_found
    assert "FACULTY_COLLISION" in types_found
    assert "SECTION_COLLISION" in types_found
    assert "ROOM_COLLISION" in types_found
