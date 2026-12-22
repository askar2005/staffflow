"""Constraint Satisfaction Problem (CSP) Timetable Solver.

Implements:
- Recursive Backtracking with Forward Checking & Domain Constraint Propagation
- Variable Ordering: Minimum Remaining Values (MRV) + Degree Heuristic (ConflictGraph)
- Value Ordering: Least Constraining Value (LCV) + Greedy Workload Balancing via heapq
- Bipartite Matching Capacity Pre-Check (Kuhn's algorithm)
- Combined Laboratory Section Allocation & Locked Session Preservation
"""

from __future__ import annotations

import heapq
import time
from collections import defaultdict
from collections.abc import Callable

from app.engine.bipartite_matcher import (
    check_room_capacity_matching,
    check_staff_capacity_matching,
)
from app.engine.conflict_graph import ConflictGraph
from app.engine.scoring import evaluate_timetable_score
from app.engine.types import (
    AlgorithmMetrics,
    AssignedSession,
    CandidateSlot,
    DayScheduleSpec,
    InfeasibilityIssue,
    RoomSpec,
    SchedulingProblem,
    ScoreBreakdown,
    SectionSpec,
    SessionVariable,
    SolverConfig,
    SolverResult,
    StaffSpec,
    SubjectSpec,
)


def _group_sections_for_combined_lab(
    sections: list[SectionSpec],
    subject: SubjectSpec,
) -> tuple[list[tuple[SectionSpec, ...]], list[InfeasibilityIssue]]:
    """
    Partition eligible sections into combined lab groups respecting min/max combined
    section counts and lab capacity.
    """
    issues: list[InfeasibilityIssue] = []
    if not sections:
        return [], issues

    if not subject.allow_combined_sections:
        return [(sec,) for sec in sections], issues

    min_sec = max(2, subject.min_combined_sections or 2)
    max_sec = max(min_sec, subject.max_combined_sections or min_sec)
    cap_limit = subject.required_lab_capacity or 9999

    if len(sections) < min_sec:
        issues.append(
            InfeasibilityIssue(
                code="COMBINED_LAB_MIN_SECTIONS_NOT_MET",
                subject_code=subject.code,
                section_names=[s.name for s in sections],
                reason=(
                    f"Combined lab '{subject.code}' requires at least {min_sec} sections, "
                    f"but only {len(sections)} active section(s) were selected."
                ),
                suggestion="Select at least 2 sections or disable combined lab sessions on the subject.",
            )
        )
        return [], issues

    # Greedy bin-packing sorted by strength descending into valid combined groups
    remaining = sorted(sections, key=lambda s: s.student_strength, reverse=True)
    groups: list[tuple[SectionSpec, ...]] = []
    idx = 0
    while idx < len(remaining):
        group: list[SectionSpec] = []
        strength_sum = 0
        while idx < len(remaining) and len(group) < max_sec:
            cand = remaining[idx]
            if strength_sum + cand.student_strength <= cap_limit or len(group) == 0:
                group.append(cand)
                strength_sum += cand.student_strength
                idx += 1
            else:
                break

        if len(group) < min_sec or strength_sum > cap_limit:
            issues.append(
                InfeasibilityIssue(
                    code="COMBINED_LAB_CAPACITY_OR_COUNT_INVALID",
                    subject_code=subject.code,
                    section_names=[s.name for s in group],
                    reason=(
                        f"Cannot form valid combined lab group for '{subject.code}' "
                        f"(group size={len(group)}, min={min_sec}, strength={strength_sum}, lab_cap={cap_limit})."
                    ),
                    suggestion="Increase required lab capacity, adjust min/max combined sections, or split sections.",
                )
            )
            return [], issues
        groups.append(tuple(group))

    return groups, issues


class TimetableCSPSolver:
    """Constraint-based solver combining CSP Backtracking, MRV, Forward Checking, LCV, and Graph conflicts."""

    def __init__(self, config: SolverConfig | None = None) -> None:
        self.config = config or SolverConfig()

    def _build_variables(
        self,
        problem: SchedulingProblem,
    ) -> tuple[
        list[SessionVariable],
        list[AssignedSession],
        dict[str, set[tuple[int, int]]],
        dict[str, set[tuple[int, int]]],
        dict[str, set[tuple[int, int]]],
        dict[str, int],
        dict[tuple[str, str], set[int]],
        list[InfeasibilityIssue],
    ]:
        issues: list[InfeasibilityIssue] = []
        staff_map = {s.id: s for s in problem.staff}
        room_map = {r.id: r for r in problem.rooms}
        section_map = {s.id: s for s in problem.sections}

        staff_busy: dict[str, set[tuple[int, int]]] = defaultdict(set)
        section_busy: dict[str, set[tuple[int, int]]] = defaultdict(set)
        room_busy: dict[str, set[tuple[int, int]]] = defaultdict(set)
        staff_hours_used: dict[str, int] = defaultdict(int)
        section_subject_days: dict[tuple[str, str], set[int]] = defaultdict(set)

        # Track locked hours already satisfied per (section_id, subject_id, session_type)
        locked_hours: dict[tuple[str, str, str], int] = defaultdict(int)
        locked_assignments: list[AssignedSession] = []

        for idx, lk in enumerate(problem.locked_sessions):
            # Only apply locked sessions belonging to selected sections
            relevant_secs = tuple(sid for sid in lk.section_ids if sid in section_map)
            if not relevant_secs:
                continue
            for p in range(lk.start_period_number, lk.start_period_number + lk.duration_periods):
                slot = (lk.day_of_week, p)
                staff_busy[lk.staff_id].add(slot)
                room_busy[lk.room_id].add(slot)
                for sec_id in relevant_secs:
                    section_busy[sec_id].add(slot)
            staff_hours_used[lk.staff_id] += lk.duration_periods
            for sec_id in relevant_secs:
                locked_hours[(sec_id, lk.subject_id, lk.session_type)] += lk.duration_periods
                if lk.session_type == "THEORY":
                    section_subject_days[(sec_id, lk.subject_id)].add(lk.day_of_week)

            locked_assignments.append(
                AssignedSession(
                    var_id=f"LOCKED::{lk.session_id}::{idx}",
                    subject_id=lk.subject_id,
                    staff_id=lk.staff_id,
                    room_id=lk.room_id,
                    section_ids=relevant_secs,
                    day_of_week=lk.day_of_week,
                    day_name=lk.day_name,
                    start_period_number=lk.start_period_number,
                    duration_periods=lk.duration_periods,
                    session_type=lk.session_type,
                    is_combined_lab=lk.is_combined_lab,
                    is_locked=True,
                )
            )

        variables: list[SessionVariable] = []

        for subj in problem.subjects:
            if not subj.is_active:
                continue

            matching_sections = [
                sec
                for sec in problem.sections
                if sec.department_id == subj.department_id
                and sec.year_of_study == subj.year_of_study
            ]
            if not matching_sections:
                continue

            eligible_staff_ids = tuple(
                st.id
                for st in staff_map.values()
                if st.is_active and subj.id in st.verified_subject_ids
            )
            if not eligible_staff_ids:
                issues.append(
                    InfeasibilityIssue(
                        code="NO_VERIFIED_FACULTY",
                        subject_code=subj.code,
                        section_names=[s.name for s in matching_sections],
                        reason=f"No active, HOD-verified faculty found for {subj.code} ({subj.name}).",
                        suggestion="Assign and HOD-verify at least one active faculty member in Staff Eligibility.",
                    )
                )
                continue

            # 1. Theory sessions (1 period per session variable for maximum distribution flexibility)
            if subj.weekly_theory_hours > 0:
                theory_rooms = tuple(
                    r.id
                    for r in room_map.values()
                    if r.is_active
                    and r.room_type == (
                        "CLASSROOM"
                        if subj.subject_type == "INTEGRATED"
                        else subj.required_room_type
                    )
                )
                for sec in matching_sections:
                    remaining_theory = max(
                        0,
                        subj.weekly_theory_hours
                        - locked_hours.get((sec.id, subj.id, "THEORY"), 0),
                    )
                    compatible_rooms = tuple(
                        rid
                        for rid in theory_rooms
                        if room_map[rid].capacity >= sec.student_strength
                    )
                    if remaining_theory > 0 and not compatible_rooms:
                        issues.append(
                            InfeasibilityIssue(
                                code="NO_COMPATIBLE_CLASSROOM",
                                subject_code=subj.code,
                                section_names=[sec.name],
                                reason=(
                                    f"No active classroom with capacity >= {sec.student_strength} "
                                    f"for {subj.code} (Section {sec.name})."
                                ),
                                suggestion="Add or activate a classroom with sufficient seating capacity.",
                            )
                        )
                        continue
                    for occ in range(1, remaining_theory + 1):
                        variables.append(
                            SessionVariable(
                                var_id=f"THEORY::{subj.id}::{sec.id}::{occ}",
                                subject_id=subj.id,
                                subject_code=subj.code,
                                subject_name=subj.name,
                                session_type="THEORY",
                                section_ids=(sec.id,),
                                duration_periods=1,
                                required_room_type="CLASSROOM",
                                required_capacity=sec.student_strength,
                                is_combined_lab=False,
                                eligible_staff_ids=eligible_staff_ids,
                                compatible_room_ids=compatible_rooms,
                                occurrence_index=occ,
                            )
                        )

            # 2. Practical / Lab sessions (contiguous duration_periods blocks, single or combined)
            if subj.weekly_practical_hours > 0:
                lab_type = subj.required_lab_type or subj.required_room_type
                block_len = max(1, subj.consecutive_periods)
                if subj.weekly_practical_hours % block_len != 0:
                    issues.append(
                        InfeasibilityIssue(
                            code="PRACTICAL_HOURS_NOT_DIVISIBLE",
                            subject_code=subj.code,
                            section_names=[s.name for s in matching_sections],
                            reason=(
                                f"Weekly practical hours ({subj.weekly_practical_hours}) for {subj.code} "
                                f"is not divisible by consecutive lab periods ({block_len})."
                            ),
                            suggestion="Adjust weekly practical hours or consecutive periods in Subject settings.",
                        )
                    )
                    continue

                groups, group_issues = _group_sections_for_combined_lab(matching_sections, subj)
                issues.extend(group_issues)
                if group_issues:
                    continue

                for grp_idx, grp in enumerate(groups, start=1):
                    combined_strength = sum(s.student_strength for s in grp)
                    req_cap = max(combined_strength, subj.required_lab_capacity)
                    compatible_labs = tuple(
                        r.id
                        for r in room_map.values()
                        if r.is_active
                        and r.room_type == lab_type
                        and r.capacity >= req_cap
                    )
                    if not compatible_labs:
                        issues.append(
                            InfeasibilityIssue(
                                code="NO_COMPATIBLE_LAB",
                                subject_code=subj.code,
                                section_names=[s.name for s in grp],
                                reason=(
                                    f"No active {lab_type} found with capacity >= {req_cap} "
                                    f"(combined strength={combined_strength}) for {subj.code}."
                                ),
                                suggestion="Add/activate a laboratory with sufficient capacity or reduce combined sections.",
                            )
                        )
                        continue

                    covered_locked = min(
                        locked_hours.get((s.id, subj.id, "PRACTICAL"), 0) for s in grp
                    )
                    remaining_practical = max(0, subj.weekly_practical_hours - covered_locked)
                    blocks_needed = remaining_practical // block_len
                    for occ in range(1, blocks_needed + 1):
                        variables.append(
                            SessionVariable(
                                var_id=f"LAB::{subj.id}::G{grp_idx}::{occ}",
                                subject_id=subj.id,
                                subject_code=subj.code,
                                subject_name=subj.name,
                                session_type="PRACTICAL",
                                section_ids=tuple(s.id for s in grp),
                                duration_periods=block_len,
                                required_room_type=lab_type,
                                required_capacity=req_cap,
                                is_combined_lab=len(grp) > 1,
                                eligible_staff_ids=eligible_staff_ids,
                                compatible_room_ids=compatible_labs,
                                occurrence_index=occ,
                            )
                        )

        return (
            variables,
            locked_assignments,
            staff_busy,
            section_busy,
            room_busy,
            staff_hours_used,
            section_subject_days,
            issues,
        )

    def _build_initial_domains(
        self,
        variables: list[SessionVariable],
        days: list[DayScheduleSpec],
        staff_map: dict[str, StaffSpec],
        staff_busy: dict[str, set[tuple[int, int]]],
        section_busy: dict[str, set[tuple[int, int]]],
        room_busy: dict[str, set[tuple[int, int]]],
        staff_hours_used: dict[str, int],
    ) -> tuple[dict[str, list[CandidateSlot]], list[InfeasibilityIssue]]:
        domains: dict[str, list[CandidateSlot]] = {}
        issues: list[InfeasibilityIssue] = []
        working_days = [d for d in days if d.is_working and d.active_period_numbers]

        for var in variables:
            candidates: list[CandidateSlot] = []
            for day in working_days:
                for p_num in day.active_period_numbers:
                    if not day.is_contiguous_block_valid(p_num, var.duration_periods):
                        continue
                    occupied = [(day.day_of_week, p_num + off) for off in range(var.duration_periods)]
                    if any(
                        slot in section_busy[sec_id]
                        for sec_id in var.section_ids
                        for slot in occupied
                    ):
                        continue

                    for sid in var.eligible_staff_ids:
                        st_spec = staff_map[sid]
                        if staff_hours_used[sid] + var.duration_periods > st_spec.max_weekly_hours:
                            continue
                        if any(slot in staff_busy[sid] for slot in occupied):
                            continue
                        for rid in var.compatible_room_ids:
                            if any(slot in room_busy[rid] for slot in occupied):
                                continue
                            candidates.append(
                                CandidateSlot(
                                    day_of_week=day.day_of_week,
                                    day_name=day.day_name,
                                    start_period=p_num,
                                    duration_periods=var.duration_periods,
                                    staff_id=sid,
                                    room_id=rid,
                                )
                            )

            if not candidates:
                issues.append(
                    InfeasibilityIssue(
                        code="EMPTY_INITIAL_DOMAIN",
                        subject_code=var.subject_code,
                        section_names=list(var.section_ids),
                        reason=(
                            f"No valid time/faculty/room slot exists for {var.subject_code} "
                            f"({var.session_type}, {var.duration_periods} consecutive period(s))."
                        ),
                        suggestion=(
                            "Verify contiguous non-break periods for labs, increase working days, "
                            "or verify additional faculty/rooms."
                        ),
                    )
                )
            domains[var.var_id] = candidates

        return domains, issues

    def _is_candidate_consistent(
        self,
        var: SessionVariable,
        cand: CandidateSlot,
        staff_map: dict[str, StaffSpec],
        staff_busy: dict[str, set[tuple[int, int]]],
        section_busy: dict[str, set[tuple[int, int]]],
        room_busy: dict[str, set[tuple[int, int]]],
        staff_hours_used: dict[str, int],
    ) -> bool:
        st = staff_map[cand.staff_id]
        if staff_hours_used[cand.staff_id] + var.duration_periods > st.max_weekly_hours:
            return False
        for p in cand.occupied_periods:
            slot = (cand.day_of_week, p)
            if slot in staff_busy[cand.staff_id]:
                return False
            if slot in room_busy[cand.room_id]:
                return False
            for sec_id in var.section_ids:
                if slot in section_busy[sec_id]:
                    return False
        return True

    def _order_candidates(
        self,
        var: SessionVariable,
        candidates: list[CandidateSlot],
        unassigned: list[SessionVariable],
        domains: dict[str, list[CandidateSlot]],
        staff_map: dict[str, StaffSpec],
        staff_hours_used: dict[str, int],
        staff_day_hours: dict[tuple[str, int], int],
        section_subject_days: dict[tuple[str, str], set[int]],
    ) -> list[CandidateSlot]:
        """
        Least Constraining Value (LCV) + Greedy Workload Balance ordered via heapq.
        """
        heap: list[tuple[float, int, CandidateSlot]] = []
        sec_set = set(var.section_ids)
        cand_periods = set(candidates[0].occupied_periods) if candidates else set()

        for idx, cand in enumerate(candidates):
            cand_periods = set(cand.occupied_periods)
            # Estimate LCV conflict count on unassigned domains
            eliminated = 0
            for other in unassigned:
                if other.var_id == var.var_id:
                    continue
                other_sec_overlap = bool(sec_set.intersection(other.section_ids))
                for oc in domains[other.var_id]:
                    if oc.day_of_week != cand.day_of_week:
                        continue
                    if not cand_periods.intersection(oc.occupied_periods):
                        continue
                    if (
                        other_sec_overlap
                        or oc.staff_id == cand.staff_id
                        or oc.room_id == cand.room_id
                    ):
                        eliminated += 1

            st = staff_map[cand.staff_id]
            utilization = (staff_hours_used[cand.staff_id] + var.duration_periods) / max(
                1, st.max_weekly_hours
            )
            same_day_theory_penalty = (
                10.0
                if var.session_type == "THEORY"
                and any(
                    cand.day_of_week in section_subject_days[(sec_id, var.subject_id)]
                    for sec_id in var.section_ids
                )
                else 0.0
            )
            pref_penalty = 0.0 if cand.day_of_week in st.preferred_working_days else 3.0
            daily_load = staff_day_hours[(cand.staff_id, cand.day_of_week)] * 1.2

            priority_score = (
                eliminated * 0.4
                + utilization * 6.0
                + same_day_theory_penalty
                + pref_penalty
                + daily_load
                + cand.day_of_week * 0.05
                + cand.start_period * 0.02
            )
            heapq.heappush(heap, (priority_score, idx, cand))

        ordered: list[CandidateSlot] = []
        while heap:
            _, _, cand = heapq.heappop(heap)
            ordered.append(cand)
        return ordered

    def solve(
        self,
        problem: SchedulingProblem,
        cancel_check: Callable[[], bool] | None = None,
    ) -> SolverResult:
        start_time = time.perf_counter()
        metrics = AlgorithmMetrics()

        staff_map = {s.id: s for s in problem.staff}
        room_map = {r.id: r for r in problem.rooms}
        working_days = [d for d in problem.days if d.is_working]

        if not working_days:
            return SolverResult(
                feasibility_status="INFEASIBLE",
                is_valid=False,
                assignments=[],
                unscheduled_variables=[],
                metrics=metrics,
                score_breakdown=ScoreBreakdown(),
                infeasibility_reasons=[
                    InfeasibilityIssue(
                        code="NO_WORKING_DAYS",
                        subject_code=None,
                        section_names=[s.name for s in problem.sections],
                        reason="No active working days or teaching periods configured.",
                        suggestion="Enable working days and periods in Working Days & Periods.",
                    )
                ],
            )

        (
            variables,
            locked_assignments,
            staff_busy,
            section_busy,
            room_busy,
            staff_hours_used,
            section_subject_days,
            build_issues,
        ) = self._build_variables(problem)

        metrics.locked_sessions_preserved = len(locked_assignments)
        metrics.total_sessions = len(variables) + len(locked_assignments)

        if build_issues:
            metrics.execution_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return SolverResult(
                feasibility_status="INFEASIBLE",
                is_valid=False,
                assignments=locked_assignments,
                unscheduled_variables=variables,
                metrics=metrics,
                score_breakdown=ScoreBreakdown(),
                infeasibility_reasons=build_issues,
            )

        if not variables:
            # Everything already satisfied by locked sessions
            score = evaluate_timetable_score(
                assignments=locked_assignments,
                days=problem.days,
                sections=problem.sections,
                staff_map=staff_map,
                rooms_map=room_map,
                config=self.config,
            )
            metrics.assigned_sessions = len(locked_assignments)
            metrics.execution_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return SolverResult(
                feasibility_status="FULLY_VALID",
                is_valid=True,
                assignments=locked_assignments,
                unscheduled_variables=[],
                metrics=metrics,
                score_breakdown=score,
                infeasibility_reasons=[],
            )

        # Bipartite Matching feasibility pre-checks (Staff & Room aggregate capacities)
        staff_ok, staff_msgs = check_staff_capacity_matching(
            variables, staff_map, staff_hours_used
        )
        if not staff_ok:
            metrics.execution_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return SolverResult(
                feasibility_status="INFEASIBLE",
                is_valid=False,
                assignments=locked_assignments,
                unscheduled_variables=variables,
                metrics=metrics,
                score_breakdown=ScoreBreakdown(),
                infeasibility_reasons=[
                    InfeasibilityIssue(
                        code="BIPARTITE_STAFF_CAPACITY_EXHAUSTED",
                        subject_code=None,
                        section_names=[s.name for s in problem.sections],
                        reason=msg,
                        suggestion="Increase staff weekly workload limits or assign additional verified faculty.",
                    )
                    for msg in staff_msgs
                ],
            )

        total_weekly_slots = sum(len(d.active_period_numbers) for d in working_days)
        room_busy_counts = {rid: len(slots) for rid, slots in room_busy.items()}
        room_ok, room_msgs = check_room_capacity_matching(
            variables, room_map, total_weekly_slots, room_busy_counts
        )
        if not room_ok:
            metrics.execution_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return SolverResult(
                feasibility_status="INFEASIBLE",
                is_valid=False,
                assignments=locked_assignments,
                unscheduled_variables=variables,
                metrics=metrics,
                score_breakdown=ScoreBreakdown(),
                infeasibility_reasons=[
                    InfeasibilityIssue(
                        code="BIPARTITE_ROOM_CAPACITY_EXHAUSTED",
                        subject_code=None,
                        section_names=[s.name for s in problem.sections],
                        reason=msg,
                        suggestion="Add or activate additional compatible classrooms or laboratories.",
                    )
                    for msg in room_msgs
                ],
            )

        # Build Conflict Graph & initial domains
        conflict_graph = ConflictGraph(variables)
        domains, domain_issues = self._build_initial_domains(
            variables,
            problem.days,
            staff_map,
            staff_busy,
            section_busy,
            room_busy,
            staff_hours_used,
        )
        if domain_issues:
            metrics.execution_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return SolverResult(
                feasibility_status="INFEASIBLE",
                is_valid=False,
                assignments=locked_assignments,
                unscheduled_variables=variables,
                metrics=metrics,
                score_breakdown=ScoreBreakdown(),
                infeasibility_reasons=domain_issues,
            )

        staff_day_hours: dict[tuple[str, int], int] = defaultdict(int)
        for la in locked_assignments:
            staff_day_hours[(la.staff_id, la.day_of_week)] += la.duration_periods

        var_map = {v.var_id: v for v in variables}
        unassigned_ids = {v.var_id for v in variables}
        current_assignments: list[AssignedSession] = []
        best_partial: list[AssignedSession] = []
        best_unassigned_ids: set[str] = set(unassigned_ids)
        aborted_by_limit = False

        def select_mrv_degree_variable() -> SessionVariable:
            # MRV + Degree heuristic + prioritize multi-period lab blocks on ties
            best_id = min(
                unassigned_ids,
                key=lambda vid: (
                    len(domains[vid]),
                    -var_map[vid].duration_periods,
                    -conflict_graph.degree(vid),
                ),
            )
            return var_map[best_id]

        def forward_check(
            assigned_var: SessionVariable,
            cand: CandidateSlot,
        ) -> dict[str, list[CandidateSlot]] | None:
            saved_domains: dict[str, list[CandidateSlot]] = {}
            assigned_periods = set(cand.occupied_periods)
            assigned_secs = set(assigned_var.section_ids)

            for other_id in unassigned_ids:
                other_var = var_map[other_id]
                other_dom = domains[other_id]
                shares_section = bool(assigned_secs.intersection(other_var.section_ids))
                needs_check = (
                    shares_section
                    or cand.staff_id in other_var.eligible_staff_ids
                    or cand.room_id in other_var.compatible_room_ids
                )
                if not needs_check:
                    continue

                filtered = []
                changed = False
                for oc in other_dom:
                    conflict = False
                    if oc.staff_id == cand.staff_id:
                        if (
                            staff_hours_used[cand.staff_id] + other_var.duration_periods
                            > staff_map[cand.staff_id].max_weekly_hours
                        ):
                            conflict = True
                        elif oc.day_of_week == cand.day_of_week and assigned_periods.intersection(
                            oc.occupied_periods
                        ):
                            conflict = True
                    if (
                        not conflict
                        and oc.day_of_week == cand.day_of_week
                        and assigned_periods.intersection(oc.occupied_periods)
                    ):
                        if shares_section or oc.room_id == cand.room_id:
                            conflict = True
                    if conflict:
                        changed = True
                    else:
                        filtered.append(oc)

                if changed:
                    if not filtered:
                        # Restore domains mutated so far before returning failure
                        for k, old_dom in saved_domains.items():
                            domains[k] = old_dom
                        metrics.constraint_rejections += 1
                        return None
                    saved_domains[other_id] = other_dom
                    domains[other_id] = filtered

            return saved_domains

        def backtrack() -> bool:
            nonlocal best_partial, best_unassigned_ids, aborted_by_limit
            if len(current_assignments) > len(best_partial):
                best_partial = list(current_assignments)
                best_unassigned_ids = set(unassigned_ids)

            if not unassigned_ids:
                return True

            if (
                metrics.nodes_explored >= self.config.max_nodes
                or (time.perf_counter() - start_time) >= self.config.time_limit_seconds
                or (cancel_check is not None and cancel_check())
            ):
                aborted_by_limit = True
                return False

            metrics.nodes_explored += 1
            var = select_mrv_degree_variable()
            unassigned_list = [var_map[vid] for vid in unassigned_ids]
            ordered_cands = self._order_candidates(
                var,
                domains[var.var_id],
                unassigned_list,
                domains,
                staff_map,
                staff_hours_used,
                staff_day_hours,
                section_subject_days,
            )

            unassigned_ids.remove(var.var_id)
            for cand in ordered_cands:
                if not self._is_candidate_consistent(
                    var,
                    cand,
                    staff_map,
                    staff_busy,
                    section_busy,
                    room_busy,
                    staff_hours_used,
                ):
                    metrics.constraint_rejections += 1
                    continue

                # Apply assignment
                occupied = [(cand.day_of_week, p) for p in cand.occupied_periods]
                for slot in occupied:
                    staff_busy[cand.staff_id].add(slot)
                    room_busy[cand.room_id].add(slot)
                    for sec_id in var.section_ids:
                        section_busy[sec_id].add(slot)
                staff_hours_used[cand.staff_id] += var.duration_periods
                staff_day_hours[(cand.staff_id, cand.day_of_week)] += var.duration_periods
                added_theory_days: list[str] = []
                if var.session_type == "THEORY":
                    for sec_id in var.section_ids:
                        if cand.day_of_week not in section_subject_days[(sec_id, var.subject_id)]:
                            section_subject_days[(sec_id, var.subject_id)].add(cand.day_of_week)
                            added_theory_days.append(sec_id)

                current_assignments.append(
                    AssignedSession(
                        var_id=var.var_id,
                        subject_id=var.subject_id,
                        staff_id=cand.staff_id,
                        room_id=cand.room_id,
                        section_ids=var.section_ids,
                        day_of_week=cand.day_of_week,
                        day_name=cand.day_name,
                        start_period_number=cand.start_period,
                        duration_periods=var.duration_periods,
                        session_type=var.session_type,
                        is_combined_lab=var.is_combined_lab,
                        is_locked=False,
                    )
                )

                saved = forward_check(var, cand)
                if saved is not None:
                    if backtrack():
                        return True
                    for k, old_dom in saved.items():
                        domains[k] = old_dom

                # Undo assignment & backtrack
                current_assignments.pop()
                for sec_id in added_theory_days:
                    section_subject_days[(sec_id, var.subject_id)].discard(cand.day_of_week)
                staff_day_hours[(cand.staff_id, cand.day_of_week)] -= var.duration_periods
                staff_hours_used[cand.staff_id] -= var.duration_periods
                for slot in occupied:
                    staff_busy[cand.staff_id].discard(slot)
                    room_busy[cand.room_id].discard(slot)
                    for sec_id in var.section_ids:
                        section_busy[sec_id].discard(slot)

                if aborted_by_limit:
                    break

            unassigned_ids.add(var.var_id)
            metrics.backtracks += 1
            return False

        solved = backtrack()
        metrics.execution_ms = round((time.perf_counter() - start_time) * 1000, 2)

        if solved:
            all_assignments = locked_assignments + current_assignments
            metrics.assigned_sessions = len(all_assignments)
            score = evaluate_timetable_score(
                assignments=all_assignments,
                days=problem.days,
                sections=problem.sections,
                staff_map=staff_map,
                rooms_map=room_map,
                config=self.config,
            )
            feasibility = (
                "FULLY_VALID" if score.total_score >= 65.0 else "VALID_SUBOPTIMAL"
            )
            return SolverResult(
                feasibility_status=feasibility,
                is_valid=True,
                assignments=all_assignments,
                unscheduled_variables=[],
                metrics=metrics,
                score_breakdown=score,
                infeasibility_reasons=[],
            )

        all_partial = locked_assignments + best_partial
        metrics.assigned_sessions = len(all_partial)
        unscheduled = [var_map[vid] for vid in sorted(best_unassigned_ids)]
        score = evaluate_timetable_score(
            assignments=all_partial,
            days=problem.days,
            sections=problem.sections,
            staff_map=staff_map,
            rooms_map=room_map,
            config=self.config,
        )
        feasibility = "INCOMPLETE" if aborted_by_limit else "INFEASIBLE"
        diagnostics = [
            InfeasibilityIssue(
                code="UNSCHEDULED_SESSION",
                subject_code=uv.subject_code,
                section_names=list(uv.section_ids),
                reason=(
                    f"Could not place {uv.subject_code} ({uv.session_type}, "
                    f"{uv.duration_periods} period(s)) within hard constraints"
                    + (" before search limit." if aborted_by_limit else ".")
                ),
                suggestion="Add eligible faculty, increase weekly room/lab availability, or unlock conflicting sessions.",
            )
            for uv in unscheduled[:10]
        ]
        return SolverResult(
            feasibility_status=feasibility,
            is_valid=False,
            assignments=all_partial,
            unscheduled_variables=unscheduled,
            metrics=metrics,
            score_breakdown=score,
            infeasibility_reasons=diagnostics,
        )
