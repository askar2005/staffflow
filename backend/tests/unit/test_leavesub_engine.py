from __future__ import annotations

from datetime import date

from app.engine.leavesub_engine import (
    AffectedClassTask,
    CandidateStaffSnapshot,
    LeaveSubRecommendationEngine,
)


def _sample_task(
    aff_id: str = "aff-1",
    *,
    subject_id: str = "sub-os",
    subject_code: str = "CS301",
    session_date: date = date(2026, 12, 7),
    day_of_week: int = 1,
    day_name: str = "Monday",
    start_period: int = 2,
    duration: int = 1,
    is_combined_lab: bool = False,
) -> AffectedClassTask:
    return AffectedClassTask(
        affected_session_id=aff_id,
        timetable_id="tt-1",
        timetable_session_id=f"ts-{aff_id}",
        original_staff_id="st-leave",
        subject_id=subject_id,
        subject_code=subject_code,
        subject_name="Operating Systems",
        department_id="dept-cse",
        section_ids=("sec-a", "sec-b") if is_combined_lab else ("sec-a",),
        section_names=("CSE Y2-A", "CSE Y2-B") if is_combined_lab else ("CSE Y2-A",),
        room_id="rm-1",
        room_code="CSE-101",
        session_date=session_date,
        day_of_week=day_of_week,
        day_name=day_name,
        start_period_number=start_period,
        duration_periods=duration,
        session_type="PRACTICAL" if is_combined_lab else "THEORY",
        is_combined_lab=is_combined_lab,
    )


def test_recommendation_engine_ranks_lower_workload_and_filters_constraints() -> None:
    task = _sample_task()
    snapshots = [
        # Original leaving staff -> ignored
        CandidateStaffSnapshot(
            staff_id="st-leave",
            staff_code="CSE-00",
            full_name="Absent Prof",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=18,
            max_consecutive_periods=3,
            preferred_working_days=(1, 2, 3, 4, 5),
            verified_subject_ids=frozenset({"sub-os"}),
        ),
        # Ideal candidate (lower workload, section continuity)
        CandidateStaffSnapshot(
            staff_id="st-priya",
            staff_code="CSE-01",
            full_name="Priya Faculty",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=20,
            max_consecutive_periods=3,
            preferred_working_days=(1, 2, 3, 4, 5),
            verified_subject_ids=frozenset({"sub-os"}),
            weekly_base_hours=10,
            day_base_hours={1: 1},
            section_familiarity_ids={"sec-a"},
        ),
        # Eligible candidate with higher workload
        CandidateStaffSnapshot(
            staff_id="st-arun",
            staff_code="CSE-02",
            full_name="Arun Faculty",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=20,
            max_consecutive_periods=3,
            preferred_working_days=(1, 2, 3, 4, 5),
            verified_subject_ids=frozenset({"sub-os"}),
            weekly_base_hours=17,
            day_base_hours={1: 4},
        ),
        # Unverified subject -> rejected
        CandidateStaffSnapshot(
            staff_id="st-unver",
            staff_code="CSE-03",
            full_name="Unverified Prof",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=20,
            max_consecutive_periods=3,
            preferred_working_days=(1, 2, 3, 4, 5),
            verified_subject_ids=frozenset(),
        ),
        # Busy during Monday P2 -> rejected
        CandidateStaffSnapshot(
            staff_id="st-busy",
            staff_code="CSE-04",
            full_name="Busy Prof",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=20,
            max_consecutive_periods=3,
            preferred_working_days=(1, 2, 3, 4, 5),
            verified_subject_ids=frozenset({"sub-os"}),
            busy_day_periods={(1, 2)},
        ),
        # On leave on 2026-12-07 P2 -> rejected
        CandidateStaffSnapshot(
            staff_id="st-onleave",
            staff_code="CSE-05",
            full_name="Leave Prof",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=20,
            max_consecutive_periods=3,
            preferred_working_days=(1, 2, 3, 4, 5),
            verified_subject_ids=frozenset({"sub-os"}),
            leave_date_periods={(date(2026, 12, 7), 2)},
        ),
        # Exceeds max weekly hours -> rejected
        CandidateStaffSnapshot(
            staff_id="st-full",
            staff_code="CSE-06",
            full_name="Full Load Prof",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=12,
            max_consecutive_periods=3,
            preferred_working_days=(1, 2, 3, 4, 5),
            verified_subject_ids=frozenset({"sub-os"}),
            weekly_base_hours=12,
        ),
        # Exceeds max consecutive periods (already teaches P1 and P3, adding P2 creates 3-period run > cap 2)
        CandidateStaffSnapshot(
            staff_id="st-consec",
            staff_code="CSE-07",
            full_name="Consec Cap Prof",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=20,
            max_consecutive_periods=2,
            preferred_working_days=(1, 2, 3, 4, 5),
            verified_subject_ids=frozenset({"sub-os"}),
            busy_day_periods={(1, 1), (1, 3)},
            weekly_base_hours=6,
        ),
    ]

    bundles = LeaveSubRecommendationEngine().recommend([task], snapshots)
    assert len(bundles) == 1
    b = bundles[0]
    assert b.is_unresolved is False
    assert [c.staff_id for c in b.candidates] == ["st-priya", "st-arun"]
    assert b.candidates[0].recommendation_score > b.candidates[1].recommendation_score
    assert b.candidates[0].rank == 1

    rej_codes = {r.staff_id: r.reason_code for r in b.rejected_candidates}
    assert rej_codes["st-unver"] == "UNVERIFIED_SUBJECT"
    assert rej_codes["st-busy"] == "TIMETABLE_COLLISION"
    assert rej_codes["st-onleave"] == "ON_LEAVE"
    assert rej_codes["st-full"] == "WORKLOAD_LIMIT_EXCEEDED"
    assert rej_codes["st-consec"] == "MAX_CONSECUTIVE_EXCEEDED"


def test_recommendation_engine_multi_session_provisional_collision_and_combined_lab() -> None:
    # Simultaneous/overlapping task + separate task + 2-period combined lab
    t1 = _sample_task("aff-1", start_period=1, duration=1)
    t2 = _sample_task("aff-2", start_period=1, duration=1)
    t_lab = _sample_task(
        "aff-lab",
        subject_id="sub-lab",
        subject_code="CS311",
        start_period=3,
        duration=2,
        is_combined_lab=True,
    )
    snapshots = [
        CandidateStaffSnapshot(
            staff_id="st-only-one",
            staff_code="CSE-01",
            full_name="Only Valid Theory & Lab",
            department_id="dept-cse",
            is_active=True,
            max_weekly_hours=18,
            max_consecutive_periods=4,
            preferred_working_days=(1, 2, 3, 4, 5),
            verified_subject_ids=frozenset({"sub-os", "sub-lab"}),
            weekly_base_hours=4,
        )
    ]

    bundles = LeaveSubRecommendationEngine().recommend([t1, t2, t_lab], snapshots)
    assert len(bundles) == 3
    by_id = {b.task.affected_session_id: b for b in bundles}
    # Combined lab (most constrained by duration / verified) gets st-only-one cleanly on P3-P4
    assert by_id["aff-lab"].is_unresolved is False
    assert by_id["aff-lab"].candidates[0].staff_id == "st-only-one"
    # Between simultaneous P1 sessions t1 and t2, one gets st-only-one and the other MUST be unresolved (no provisional double-booking)
    p1_assigned = [b for b in (by_id["aff-1"], by_id["aff-2"]) if not b.is_unresolved]
    p1_unresolved = [b for b in (by_id["aff-1"], by_id["aff-2"]) if b.is_unresolved]
    assert len(p1_assigned) == 1
    assert len(p1_unresolved) == 1
