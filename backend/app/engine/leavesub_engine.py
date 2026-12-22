"""LeaveSub Python DSA Substitute Recommendation Engine.

Implements constraint-filtered, heap-ranked substitute faculty recommendation for
approved faculty leaves while preserving Phase 2 eligibility/workload limits and
Phase 3 timetable collision guarantees.
"""

from __future__ import annotations

import heapq
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class AffectedClassTask:
    affected_session_id: str
    timetable_id: str
    timetable_session_id: str
    original_staff_id: str
    subject_id: str
    subject_code: str
    subject_name: str
    department_id: str
    section_ids: tuple[str, ...]
    section_names: tuple[str, ...]
    room_id: str
    room_code: str
    session_date: date
    day_of_week: int
    day_name: str
    start_period_number: int
    duration_periods: int
    session_type: str
    is_combined_lab: bool

    @property
    def occupied_periods(self) -> tuple[int, ...]:
        return tuple(
            range(self.start_period_number, self.start_period_number + self.duration_periods)
        )


@dataclass
class CandidateStaffSnapshot:
    staff_id: str
    staff_code: str
    full_name: str
    department_id: str
    is_active: bool
    max_weekly_hours: int
    max_consecutive_periods: int | None
    preferred_working_days: tuple[int, ...]
    verified_subject_ids: frozenset[str]
    qualifications: tuple[str, ...] = ()
    busy_day_periods: set[tuple[int, int]] = field(default_factory=set)
    leave_date_periods: set[tuple[date, int]] = field(default_factory=set)
    confirmed_sub_date_periods: set[tuple[date, int]] = field(default_factory=set)
    weekly_base_hours: int = 0
    weekly_confirmed_sub_hours_by_week: dict[tuple[int, int], int] = field(default_factory=dict)
    day_base_hours: dict[int, int] = field(default_factory=dict)
    section_familiarity_ids: set[str] = field(default_factory=set)
    prior_substitute_count: int = 0


@dataclass
class RejectedCandidateReason:
    staff_id: str
    staff_code: str
    full_name: str
    reason_code: str
    reason: str


@dataclass
class RankedSubstituteCandidate:
    staff_id: str
    staff_code: str
    full_name: str
    rank: int
    recommendation_score: float
    current_weekly_hours: int
    max_weekly_hours: int
    remaining_capacity_hours: int
    reasoning: list[str]
    score_breakdown: dict[str, float]


@dataclass
class SessionRecommendationBundle:
    task: AffectedClassTask
    candidates: list[RankedSubstituteCandidate]
    rejected_candidates: list[RejectedCandidateReason]
    is_unresolved: bool


def _iso_week_key(d: date) -> tuple[int, int]:
    iso = d.isocalendar()
    return (iso.year, iso.week)


def _max_consecutive_run_for_day(periods_set: set[int]) -> int:
    if not periods_set:
        return 0
    sorted_p = sorted(periods_set)
    best = 1
    cur = 1
    for idx in range(1, len(sorted_p)):
        if sorted_p[idx] == sorted_p[idx - 1] + 1:
            cur += 1
            best = max(best, cur)
        else:
            cur = 1
    return best


class LeaveSubRecommendationEngine:
    """Evaluates and ranks substitute faculty across single or multi-session leaves."""

    def __init__(self, *, require_same_department: bool = True) -> None:
        self.require_same_department = require_same_department

    def _check_hard_constraints(
        self,
        task: AffectedClassTask,
        staff: CandidateStaffSnapshot,
        provisional_date_periods: set[tuple[date, int]],
        provisional_week_hours: int,
    ) -> RejectedCandidateReason | None:
        if staff.staff_id == task.original_staff_id:
            return RejectedCandidateReason(
                staff.staff_id,
                staff.staff_code,
                staff.full_name,
                "ORIGINAL_FACULTY",
                "Cannot assign the absent faculty member as their own substitute.",
            )
        if not staff.is_active:
            return RejectedCandidateReason(
                staff.staff_id,
                staff.staff_code,
                staff.full_name,
                "INACTIVE_FACULTY",
                "Faculty profile is currently inactive.",
            )
        if self.require_same_department and staff.department_id != task.department_id:
            return RejectedCandidateReason(
                staff.staff_id,
                staff.staff_code,
                staff.full_name,
                "DEPARTMENT_MISMATCH",
                "Faculty belongs to a different department.",
            )
        if task.subject_id not in staff.verified_subject_ids:
            return RejectedCandidateReason(
                staff.staff_id,
                staff.staff_code,
                staff.full_name,
                "UNVERIFIED_SUBJECT",
                f"Faculty lacks HOD-verified eligibility for {task.subject_code}.",
            )

        needed_periods = task.occupied_periods
        for p in needed_periods:
            if (task.day_of_week, p) in staff.busy_day_periods:
                return RejectedCandidateReason(
                    staff.staff_id,
                    staff.staff_code,
                    staff.full_name,
                    "TIMETABLE_COLLISION",
                    f"Already teaches a scheduled class on {task.day_name} Period {p}.",
                )
            if (task.session_date, p) in staff.leave_date_periods:
                return RejectedCandidateReason(
                    staff.staff_id,
                    staff.staff_code,
                    staff.full_name,
                    "ON_LEAVE",
                    f"Faculty is on approved/pending leave on {task.session_date.isoformat()} Period {p}.",
                )
            if (task.session_date, p) in staff.confirmed_sub_date_periods:
                return RejectedCandidateReason(
                    staff.staff_id,
                    staff.staff_code,
                    staff.full_name,
                    "SUBSTITUTE_DOUBLE_BOOKED",
                    f"Already holds a confirmed substitution on {task.session_date.isoformat()} Period {p}.",
                )
            if (task.session_date, p) in provisional_date_periods:
                return RejectedCandidateReason(
                    staff.staff_id,
                    staff.staff_code,
                    staff.full_name,
                    "PROVISIONAL_COLLISION",
                    f"Provisionally allocated to another affected session on {task.session_date.isoformat()} Period {p}.",
                )

        wk = _iso_week_key(task.session_date)
        confirmed_wk_hrs = staff.weekly_confirmed_sub_hours_by_week.get(wk, 0)
        projected_hours = (
            staff.weekly_base_hours + confirmed_wk_hrs + provisional_week_hours + task.duration_periods
        )
        if projected_hours > staff.max_weekly_hours:
            return RejectedCandidateReason(
                staff.staff_id,
                staff.staff_code,
                staff.full_name,
                "WORKLOAD_LIMIT_EXCEEDED",
                f"Projected weekly load ({projected_hours} hrs) would exceed limit ({staff.max_weekly_hours} hrs).",
            )

        if staff.max_consecutive_periods is not None:
            day_periods = {
                p for (dow, p) in staff.busy_day_periods if dow == task.day_of_week
            }
            day_periods.update(
                p for (d, p) in staff.confirmed_sub_date_periods if d == task.session_date
            )
            day_periods.update(
                p for (d, p) in provisional_date_periods if d == task.session_date
            )
            day_periods.update(needed_periods)
            consec_run = _max_consecutive_run_for_day(day_periods)
            if consec_run > staff.max_consecutive_periods:
                return RejectedCandidateReason(
                    staff.staff_id,
                    staff.staff_code,
                    staff.full_name,
                    "MAX_CONSECUTIVE_EXCEEDED",
                    f"Assignment creates {consec_run} consecutive periods, exceeding limit of {staff.max_consecutive_periods}.",
                )

        return None

    def _score_candidate(
        self,
        task: AffectedClassTask,
        staff: CandidateStaffSnapshot,
        provisional_date_periods: set[tuple[date, int]],
        provisional_week_hours: int,
    ) -> RankedSubstituteCandidate:
        wk = _iso_week_key(task.session_date)
        current_hours = (
            staff.weekly_base_hours
            + staff.weekly_confirmed_sub_hours_by_week.get(wk, 0)
            + provisional_week_hours
        )
        projected_hours = current_hours + task.duration_periods
        remaining_after = max(0, staff.max_weekly_hours - projected_hours)

        # 1. Workload capacity score (35%)
        capacity_ratio = (
            (staff.max_weekly_hours - projected_hours) / max(1, staff.max_weekly_hours)
        )
        workload_score = round(max(0.0, min(100.0, capacity_ratio * 100.0)), 2)

        # 2. Daily load balance score (25%)
        day_sub_periods = sum(
            1
            for (d, _) in staff.confirmed_sub_date_periods
            if d == task.session_date
        ) + sum(1 for (d, _) in provisional_date_periods if d == task.session_date)
        total_day_load = staff.day_base_hours.get(task.day_of_week, 0) + day_sub_periods
        daily_score = round(max(0.0, 100.0 - total_day_load * 14.0), 2)

        # 3. Continuity, qualification & working-day preference (20%)
        continuity_raw = 60.0
        has_section_continuity = bool(staff.section_familiarity_ids.intersection(task.section_ids))
        if has_section_continuity:
            continuity_raw += 25.0
        if task.day_of_week in staff.preferred_working_days:
            continuity_raw += 10.0
        if any("ph.d" in q.lower() or "doctor" in q.lower() for q in staff.qualifications):
            continuity_raw += 5.0
        continuity_score = round(min(100.0, continuity_raw), 2)

        # 4. Fairness & consecutive fatigue avoidance (20%)
        day_occupied = {
            p for (dow, p) in staff.busy_day_periods if dow == task.day_of_week
        } | {
            p for (d, p) in staff.confirmed_sub_date_periods if d == task.session_date
        } | {
            p for (d, p) in provisional_date_periods if d == task.session_date
        }
        has_adjacent = any(
            (p - 1 in day_occupied) or (p + 1 in day_occupied) for p in task.occupied_periods
        )
        fairness_raw = 100.0 - min(45.0, staff.prior_substitute_count * 10.0) - (15.0 if has_adjacent else 0.0)
        fairness_score = round(max(0.0, fairness_raw), 2)

        total_score = round(
            0.35 * workload_score
            + 0.25 * daily_score
            + 0.20 * continuity_score
            + 0.20 * fairness_score,
            2,
        )

        reasons = [
            f"HOD-verified eligibility for {task.subject_code} ({task.session_type}).",
            f"Free on {task.day_name} ({task.session_date.isoformat()}) during Period(s) {', '.join(map(str, task.occupied_periods))} with zero timetable/leave collisions.",
            f"Current weekly workload: {current_hours} / {staff.max_weekly_hours} hrs ({remaining_after} hrs spare capacity after cover).",
        ]
        if has_section_continuity:
            reasons.append("Teaches participating section(s) regularly (strong academic continuity).")
        if total_day_load == 0:
            reasons.append(f"Light daily teaching load on {task.day_name} ({total_day_load} existing hrs).")
        else:
            reasons.append(f"Existing load on {task.day_name}: {total_day_load} hr(s).")

        return RankedSubstituteCandidate(
            staff_id=staff.staff_id,
            staff_code=staff.staff_code,
            full_name=staff.full_name,
            rank=0,
            recommendation_score=total_score,
            current_weekly_hours=current_hours,
            max_weekly_hours=staff.max_weekly_hours,
            remaining_capacity_hours=max(0, staff.max_weekly_hours - current_hours),
            reasoning=reasons,
            score_breakdown={
                "total_score": total_score,
                "workload_capacity_score": workload_score,
                "daily_load_score": daily_score,
                "continuity_qualification_score": continuity_score,
                "fairness_consecutive_score": fairness_score,
            },
        )

    def recommend(
        self,
        tasks: list[AffectedClassTask],
        staff_snapshots: list[CandidateStaffSnapshot],
        *,
        top_k: int = 5,
    ) -> list[SessionRecommendationBundle]:
        if not tasks:
            return []

        # Pass 1: count initial eligible candidates per task for MRV ordering
        def _count_eligible(task: AffectedClassTask) -> int:
            cnt = 0
            for st in staff_snapshots:
                if self._check_hard_constraints(task, st, set(), 0) is None:
                    cnt += 1
            return cnt

        ordered_tasks = sorted(
            tasks,
            key=lambda t: (_count_eligible(t), -t.duration_periods, t.session_date, t.start_period_number),
        )

        # Provisional bookings accumulated sequentially across multi-session leaves
        provisional_slots: dict[str, set[tuple[date, int]]] = defaultdict(set)
        provisional_week_hours: dict[tuple[str, tuple[int, int]], int] = defaultdict(int)
        bundles_by_id: dict[str, SessionRecommendationBundle] = {}

        for task in ordered_tasks:
            wk = _iso_week_key(task.session_date)
            min_heap: list[tuple[float, int, str, RankedSubstituteCandidate]] = []
            rejected: list[RejectedCandidateReason] = []

            for st in staff_snapshots:
                if st.staff_id == task.original_staff_id:
                    continue
                rejection = self._check_hard_constraints(
                    task,
                    st,
                    provisional_slots[st.staff_id],
                    provisional_week_hours[(st.staff_id, wk)],
                )
                if rejection is not None:
                    if rejection.reason_code in (
                        "UNVERIFIED_SUBJECT",
                        "TIMETABLE_COLLISION",
                        "ON_LEAVE",
                        "SUBSTITUTE_DOUBLE_BOOKED",
                        "PROVISIONAL_COLLISION",
                        "WORKLOAD_LIMIT_EXCEEDED",
                        "MAX_CONSECUTIVE_EXCEEDED",
                    ):
                        rejected.append(rejection)
                    continue

                scored = self._score_candidate(
                    task,
                    st,
                    provisional_slots[st.staff_id],
                    provisional_week_hours[(st.staff_id, wk)],
                )
                heapq.heappush(
                    min_heap,
                    (
                        -scored.recommendation_score,
                        scored.current_weekly_hours,
                        scored.staff_code,
                        scored,
                    ),
                )

            ranked: list[RankedSubstituteCandidate] = []
            while min_heap and len(ranked) < top_k:
                _, _, _, cand = heapq.heappop(min_heap)
                cand.rank = len(ranked) + 1
                ranked.append(cand)

            # Reserve top candidate provisionally so subsequent affected sessions avoid collisions & load spikes
            if ranked:
                top = ranked[0]
                for p in task.occupied_periods:
                    provisional_slots[top.staff_id].add((task.session_date, p))
                provisional_week_hours[(top.staff_id, wk)] += task.duration_periods

            bundles_by_id[task.affected_session_id] = SessionRecommendationBundle(
                task=task,
                candidates=ranked,
                rejected_candidates=rejected,
                is_unresolved=(len(ranked) == 0),
            )

        # Return in chronological order of the original tasks
        return [
            bundles_by_id[t.affected_session_id]
            for t in sorted(tasks, key=lambda x: (x.session_date, x.start_period_number))
        ]
