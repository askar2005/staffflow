"""Soft-constraint weighted scoring for generated timetables."""

from collections import defaultdict
from statistics import pstdev

from app.engine.types import (
    AssignedSession,
    DayScheduleSpec,
    RoomSpec,
    ScoreBreakdown,
    SectionSpec,
    SolverConfig,
    StaffSpec,
)


def evaluate_timetable_score(
    *,
    assignments: list[AssignedSession],
    days: list[DayScheduleSpec],
    sections: list[SectionSpec],
    staff_map: dict[str, StaffSpec],
    rooms_map: dict[str, RoomSpec],
    config: SolverConfig,
) -> ScoreBreakdown:
    if not assignments:
        return ScoreBreakdown()

    working_days = [d for d in days if d.is_working]
    total_teaching_slots = sum(len(d.active_period_numbers) for d in working_days)

    # 1. Faculty workload balance score (0..100)
    staff_hours: dict[str, int] = defaultdict(int)
    staff_day_periods: dict[tuple[str, int], list[int]] = defaultdict(list)
    preferred_hits = 0
    for a in assignments:
        staff_hours[a.staff_id] += a.duration_periods
        for p in range(a.start_period_number, a.start_period_number + a.duration_periods):
            staff_day_periods[(a.staff_id, a.day_of_week)].append(p)
        spec = staff_map.get(a.staff_id)
        if spec and a.day_of_week in spec.preferred_working_days:
            preferred_hits += 1

    ratios = [
        staff_hours[sid] / max(1, staff_map[sid].max_weekly_hours)
        for sid in staff_hours
        if sid in staff_map
    ]
    spread_penalty = pstdev(ratios) * 100.0 if len(ratios) > 1 else 0.0
    pref_bonus = (preferred_hits / len(assignments)) * 20.0
    workload_balance_score = round(max(0.0, min(100.0, 80.0 - spread_penalty + pref_bonus)), 2)

    # 2. Faculty gap & consecutive-period penalty score (0..100)
    total_gaps = 0
    consec_excess = 0
    for (sid, _day), plist in staff_day_periods.items():
        ordered = sorted(set(plist))
        if len(ordered) >= 2:
            span = ordered[-1] - ordered[0] + 1
            total_gaps += max(0, span - len(ordered))
        spec = staff_map.get(sid)
        limit = spec.max_consecutive_periods if spec and spec.max_consecutive_periods else 3
        run = 1
        for i in range(1, len(ordered)):
            if ordered[i] == ordered[i - 1] + 1:
                run += 1
                if run > limit:
                    consec_excess += 1
            else:
                run = 1

    faculty_gap_score = round(
        max(0.0, min(100.0, 100.0 - (total_gaps * 5.0) - (consec_excess * 10.0))),
        2,
    )

    # 3. Section distribution score (avoid duplicate theory same-day + minimize section gaps)
    section_day_periods: dict[tuple[str, int], list[int]] = defaultdict(list)
    section_subject_days: dict[tuple[str, str], list[int]] = defaultdict(list)
    for a in assignments:
        for sec_id in a.section_ids:
            for p in range(a.start_period_number, a.start_period_number + a.duration_periods):
                section_day_periods[(sec_id, a.day_of_week)].append(p)
            if a.session_type == "THEORY":
                section_subject_days[(sec_id, a.subject_id)].append(a.day_of_week)

    same_day_dups = 0
    for dlist in section_subject_days.values():
        same_day_dups += max(0, len(dlist) - len(set(dlist)))

    sec_gaps = 0
    for plist in section_day_periods.values():
        ordered = sorted(set(plist))
        if len(ordered) >= 2:
            sec_gaps += max(0, (ordered[-1] - ordered[0] + 1) - len(ordered))

    section_distribution_score = round(
        max(0.0, min(100.0, 100.0 - (same_day_dups * 8.0) - (sec_gaps * 3.0))),
        2,
    )

    # 4. Resource utilization score (how tightly rooms are matched to student capacity)
    fit_scores: list[float] = []
    sec_strength_map = {s.id: s.student_strength for s in sections}
    for a in assignments:
        room = rooms_map.get(a.room_id)
        if not room or room.capacity <= 0:
            continue
        strength = sum(sec_strength_map.get(sid, 0) for sid in a.section_ids)
        ratio = min(1.0, strength / room.capacity)
        fit_scores.append(60.0 + ratio * 40.0)
    resource_utilization_score = round(
        sum(fit_scores) / len(fit_scores) if fit_scores else (100.0 if total_teaching_slots else 0.0),
        2,
    )

    total_score = round(
        workload_balance_score * config.weight_workload_balance
        + faculty_gap_score * config.weight_faculty_gaps
        + section_distribution_score * config.weight_section_distribution
        + resource_utilization_score * config.weight_resource_utilization,
        2,
    )

    return ScoreBreakdown(
        total_score=total_score,
        workload_balance_score=workload_balance_score,
        faculty_gap_score=faculty_gap_score,
        section_distribution_score=section_distribution_score,
        resource_utilization_score=resource_utilization_score,
    )
