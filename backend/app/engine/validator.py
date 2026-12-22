"""Independent Timetable Collision & Hard-Constraint Validator.

Validates any timetable allocation completely independently of the CSP generator,
checking all 17 hard constraints before approval, publishing, or after manual edits.
"""

from collections import defaultdict

from app.engine.types import (
    AssignedSession,
    ConflictDetail,
    DayScheduleSpec,
    RoomSpec,
    SectionSpec,
    StaffSpec,
    SubjectSpec,
)


def validate_timetable_allocations(
    *,
    sessions: list[AssignedSession],
    days: list[DayScheduleSpec],
    sections: list[SectionSpec],
    subjects: list[SubjectSpec],
    staff_list: list[StaffSpec],
    rooms: list[RoomSpec],
    check_completeness: bool = True,
) -> list[ConflictDetail]:
    conflicts: list[ConflictDetail] = []

    day_map = {d.day_of_week: d for d in days}
    section_map = {s.id: s for s in sections}
    subject_map = {s.id: s for s in subjects}
    staff_map = {s.id: s for s in staff_list}
    room_map = {r.id: r for r in rooms}

    staff_slots: dict[tuple[str, int, int], list[AssignedSession]] = defaultdict(list)
    section_slots: dict[tuple[str, int, int], list[AssignedSession]] = defaultdict(list)
    room_slots: dict[tuple[str, int, int], list[AssignedSession]] = defaultdict(list)
    staff_hours: dict[str, int] = defaultdict(int)
    covered_hours: dict[tuple[str, str, str], int] = defaultdict(int)

    for sess in sessions:
        subj = subject_map.get(sess.subject_id)
        st = staff_map.get(sess.staff_id)
        rm = room_map.get(sess.room_id)
        day_spec = day_map.get(sess.day_of_week)

        sec_names = [
            section_map[sid].name if sid in section_map else sid
            for sid in sess.section_ids
        ]
        subj_code = subj.code if subj else sess.subject_id
        st_name = st.full_name if st else sess.staff_id
        rm_code = rm.code if rm else sess.room_id

        # 1. Working day & period / break checks
        if day_spec is None or not day_spec.is_working:
            conflicts.append(
                ConflictDetail(
                    conflict_type="NON_WORKING_DAY_COLLISION",
                    day_of_week=sess.day_of_week,
                    day_name=sess.day_name,
                    period_number=sess.start_period_number,
                    subject_code=subj_code,
                    section_names=sec_names,
                    faculty_name=st_name,
                    room_code=rm_code,
                    explanation=f"{sess.day_name} is configured as a non-working day.",
                    suggested_correction="Move this session to an active working day.",
                )
            )
        else:
            active_periods = set(day_spec.active_period_numbers)
            for off in range(sess.duration_periods):
                p_num = sess.start_period_number + off
                if p_num not in active_periods:
                    conflicts.append(
                        ConflictDetail(
                            conflict_type="INVALID_PERIOD",
                            day_of_week=sess.day_of_week,
                            day_name=sess.day_name,
                            period_number=p_num,
                            subject_code=subj_code,
                            section_names=sec_names,
                            faculty_name=st_name,
                            room_code=rm_code,
                            explanation=f"Period {p_num} on {sess.day_name} is not an active teaching/lab period.",
                            suggested_correction="Select an active configured teaching period.",
                        )
                    )
            if sess.duration_periods > 1 and not day_spec.is_contiguous_block_valid(
                sess.start_period_number, sess.duration_periods
            ):
                conflicts.append(
                    ConflictDetail(
                        conflict_type="BREAK_COLLISION",
                        day_of_week=sess.day_of_week,
                        day_name=sess.day_name,
                        period_number=sess.start_period_number,
                        subject_code=subj_code,
                        section_names=sec_names,
                        faculty_name=st_name,
                        room_code=rm_code,
                        explanation=(
                            f"Multi-period session ({sess.duration_periods} periods from Period {sess.start_period_number}) "
                            f"crosses a break interval or missing period on {sess.day_name}."
                        ),
                        suggested_correction="Schedule multi-period labs within a contiguous non-break block.",
                    )
                )

        # 2. Staff active & HOD-verified eligibility checks
        if st is None or not st.is_active:
            conflicts.append(
                ConflictDetail(
                    conflict_type="FACULTY_INACTIVE",
                    day_of_week=sess.day_of_week,
                    day_name=sess.day_name,
                    period_number=sess.start_period_number,
                    subject_code=subj_code,
                    section_names=sec_names,
                    faculty_name=st_name,
                    room_code=rm_code,
                    explanation=f"Assigned faculty '{st_name}' is inactive.",
                    suggested_correction="Reassign to an active, HOD-verified faculty member.",
                )
            )
        elif sess.subject_id not in st.verified_subject_ids:
            conflicts.append(
                ConflictDetail(
                    conflict_type="ELIGIBILITY_VIOLATION",
                    day_of_week=sess.day_of_week,
                    day_name=sess.day_name,
                    period_number=sess.start_period_number,
                    subject_code=subj_code,
                    section_names=sec_names,
                    faculty_name=st_name,
                    room_code=rm_code,
                    explanation=f"Faculty '{st_name}' does not have HOD-verified eligibility for '{subj_code}'.",
                    suggested_correction="Verify eligibility in Staff Eligibility or choose a verified faculty member.",
                )
            )

        # 3. Room active, type compatibility & capacity checks
        total_strength = sum(
            section_map[sid].student_strength for sid in sess.section_ids if sid in section_map
        )
        if rm is None or not rm.is_active:
            conflicts.append(
                ConflictDetail(
                    conflict_type="ROOM_INACTIVE",
                    day_of_week=sess.day_of_week,
                    day_name=sess.day_name,
                    period_number=sess.start_period_number,
                    subject_code=subj_code,
                    section_names=sec_names,
                    faculty_name=st_name,
                    room_code=rm_code,
                    explanation=f"Room '{rm_code}' is inactive or missing.",
                    suggested_correction="Assign an active classroom or laboratory.",
                )
            )
        else:
            expected_type = (
                (subj.required_lab_type or subj.required_room_type)
                if (subj and sess.session_type == "PRACTICAL")
                else ("CLASSROOM" if subj and subj.subject_type == "INTEGRATED" else (subj.required_room_type if subj else rm.room_type))
            )
            if rm.room_type != expected_type:
                conflicts.append(
                    ConflictDetail(
                        conflict_type="ROOM_TYPE_MISMATCH",
                        day_of_week=sess.day_of_week,
                        day_name=sess.day_name,
                        period_number=sess.start_period_number,
                        subject_code=subj_code,
                        section_names=sec_names,
                        faculty_name=st_name,
                        room_code=rm_code,
                        explanation=f"Room '{rm_code}' ({rm.room_type}) is incompatible with required type '{expected_type}'.",
                        suggested_correction=f"Choose an active {expected_type}.",
                    )
                )
            if rm.capacity < total_strength:
                conflicts.append(
                    ConflictDetail(
                        conflict_type=(
                            "COMBINED_LAB_CAPACITY_VIOLATION"
                            if sess.is_combined_lab
                            else "ROOM_CAPACITY_VIOLATION"
                        ),
                        day_of_week=sess.day_of_week,
                        day_name=sess.day_name,
                        period_number=sess.start_period_number,
                        subject_code=subj_code,
                        section_names=sec_names,
                        faculty_name=st_name,
                        room_code=rm_code,
                        explanation=(
                            f"Total student strength ({total_strength}) exceeds room '{rm_code}' capacity ({rm.capacity})."
                        ),
                        suggested_correction="Move to a larger room/lab or reduce combined sections.",
                    )
                )

        # 4. Lab consecutive-period & combined-section rules
        if subj and sess.session_type == "PRACTICAL":
            if sess.duration_periods != subj.consecutive_periods:
                conflicts.append(
                    ConflictDetail(
                        conflict_type="LAB_CONSECUTIVE_VIOLATION",
                        day_of_week=sess.day_of_week,
                        day_name=sess.day_name,
                        period_number=sess.start_period_number,
                        subject_code=subj_code,
                        section_names=sec_names,
                        faculty_name=st_name,
                        room_code=rm_code,
                        explanation=(
                            f"Practical session for {subj_code} has {sess.duration_periods} consecutive period(s), "
                            f"expected {subj.consecutive_periods}."
                        ),
                    )
                )
            if len(sess.section_ids) > 1 and not subj.allow_combined_sections:
                conflicts.append(
                    ConflictDetail(
                        conflict_type="COMBINED_SECTION_COUNT_VIOLATION",
                        day_of_week=sess.day_of_week,
                        day_name=sess.day_name,
                        period_number=sess.start_period_number,
                        subject_code=subj_code,
                        section_names=sec_names,
                        faculty_name=st_name,
                        room_code=rm_code,
                        explanation=f"{subj_code} does not allow combined lab sections.",
                    )
                )
            elif subj.allow_combined_sections:
                min_s = subj.min_combined_sections or 2
                max_s = subj.max_combined_sections or min_s
                if not (min_s <= len(sess.section_ids) <= max_s):
                    conflicts.append(
                        ConflictDetail(
                            conflict_type="COMBINED_SECTION_COUNT_VIOLATION",
                            day_of_week=sess.day_of_week,
                            day_name=sess.day_name,
                            period_number=sess.start_period_number,
                            subject_code=subj_code,
                            section_names=sec_names,
                            faculty_name=st_name,
                            room_code=rm_code,
                            explanation=(
                                f"Combined lab for {subj_code} has {len(sess.section_ids)} section(s); "
                                f"configured range is {min_s}–{max_s}."
                            ),
                        )
                    )

        # Accumulate occupancy maps
        staff_hours[sess.staff_id] += sess.duration_periods
        for sec_id in sess.section_ids:
            covered_hours[(sec_id, sess.subject_id, sess.session_type)] += sess.duration_periods

        for off in range(sess.duration_periods):
            p_num = sess.start_period_number + off
            staff_slots[(sess.staff_id, sess.day_of_week, p_num)].append(sess)
            room_slots[(sess.room_id, sess.day_of_week, p_num)].append(sess)
            for sec_id in sess.section_ids:
                section_slots[(sec_id, sess.day_of_week, p_num)].append(sess)

    # 5. Resource Collisions (Faculty, Section, Room/Lab)
    for (sid, dow, p_num), group in staff_slots.items():
        if len(group) > 1:
            st = staff_map.get(sid)
            dname = group[0].day_name
            conflicts.append(
                ConflictDetail(
                    conflict_type="FACULTY_COLLISION",
                    day_of_week=dow,
                    day_name=dname,
                    period_number=p_num,
                    subject_code=", ".join(
                        subject_map[g.subject_id].code if g.subject_id in subject_map else g.subject_id
                        for g in group
                    ),
                    section_names=[
                        section_map[sec_id].name if sec_id in section_map else sec_id
                        for g in group
                        for sec_id in g.section_ids
                    ],
                    faculty_name=st.full_name if st else sid,
                    room_code=None,
                    explanation=(
                        f"Faculty '{st.full_name if st else sid}' is double-booked on {dname} Period {p_num} "
                        f"across {len(group)} sessions."
                    ),
                    suggested_correction="Move one conflicting session to an empty slot or assign another verified faculty member.",
                )
            )

    for (sec_id, dow, p_num), group in section_slots.items():
        if len(group) > 1:
            sec = section_map.get(sec_id)
            dname = group[0].day_name
            conflicts.append(
                ConflictDetail(
                    conflict_type="SECTION_COLLISION",
                    day_of_week=dow,
                    day_name=dname,
                    period_number=p_num,
                    subject_code=", ".join(
                        subject_map[g.subject_id].code if g.subject_id in subject_map else g.subject_id
                        for g in group
                    ),
                    section_names=[sec.name if sec else sec_id],
                    faculty_name=None,
                    room_code=None,
                    explanation=(
                        f"Section '{sec.name if sec else sec_id}' has {len(group)} simultaneous classes on {dname} Period {p_num}."
                    ),
                    suggested_correction="Reschedule one class to a free period for this section.",
                )
            )

    for (rid, dow, p_num), group in room_slots.items():
        if len(group) > 1:
            rm = room_map.get(rid)
            dname = group[0].day_name
            is_lab = rm is not None and rm.room_type != "CLASSROOM"
            conflicts.append(
                ConflictDetail(
                    conflict_type="LAB_COLLISION" if is_lab else "ROOM_COLLISION",
                    day_of_week=dow,
                    day_name=dname,
                    period_number=p_num,
                    subject_code=", ".join(
                        subject_map[g.subject_id].code if g.subject_id in subject_map else g.subject_id
                        for g in group
                    ),
                    section_names=[
                        section_map[sec_id].name if sec_id in section_map else sec_id
                        for g in group
                        for sec_id in g.section_ids
                    ],
                    faculty_name=None,
                    room_code=rm.code if rm else rid,
                    explanation=(
                        f"{'Laboratory' if is_lab else 'Classroom'} '{rm.code if rm else rid}' is double-booked "
                        f"on {dname} Period {p_num}."
                    ),
                    suggested_correction="Assign an alternate available room/lab or move one session.",
                )
            )

    # 6. Faculty weekly workload limit checks
    for sid, hrs in staff_hours.items():
        st = staff_map.get(sid)
        if st and hrs > st.max_weekly_hours:
            conflicts.append(
                ConflictDetail(
                    conflict_type="STAFF_WORKLOAD_EXCEEDED",
                    day_of_week=None,
                    day_name=None,
                    period_number=None,
                    subject_code=None,
                    section_names=[],
                    faculty_name=st.full_name,
                    room_code=None,
                    explanation=(
                        f"Faculty '{st.full_name}' assigned {hrs} hrs/week, exceeding maximum limit of {st.max_weekly_hours} hrs/week."
                    ),
                    suggested_correction="Reassign sessions to another verified faculty member or raise workload cap.",
                )
            )

    # 7. Subject weekly hour fulfillment checks
    if check_completeness:
        for sec in sections:
            for subj in subjects:
                if not subj.is_active:
                    continue
                if subj.department_id != sec.department_id or subj.year_of_study != sec.year_of_study:
                    continue
                if subj.weekly_theory_hours > 0:
                    actual_t = covered_hours.get((sec.id, subj.id, "THEORY"), 0)
                    if actual_t != subj.weekly_theory_hours:
                        conflicts.append(
                            ConflictDetail(
                                conflict_type=(
                                    "MISSING_SUBJECT_SESSION"
                                    if actual_t < subj.weekly_theory_hours
                                    else "WEEKLY_HOURS_MISMATCH"
                                ),
                                day_of_week=None,
                                day_name=None,
                                period_number=None,
                                subject_code=subj.code,
                                section_names=[sec.name],
                                faculty_name=None,
                                room_code=None,
                                explanation=(
                                    f"Theory hours for {subj.code} (Section {sec.name}): "
                                    f"scheduled {actual_t}h vs required {subj.weekly_theory_hours}h."
                                ),
                            )
                        )
                if subj.weekly_practical_hours > 0:
                    actual_p = covered_hours.get((sec.id, subj.id, "PRACTICAL"), 0)
                    if actual_p != subj.weekly_practical_hours:
                        conflicts.append(
                            ConflictDetail(
                                conflict_type=(
                                    "MISSING_SUBJECT_SESSION"
                                    if actual_p < subj.weekly_practical_hours
                                    else "WEEKLY_HOURS_MISMATCH"
                                ),
                                day_of_week=None,
                                day_name=None,
                                period_number=None,
                                subject_code=subj.code,
                                section_names=[sec.name],
                                faculty_name=None,
                                room_code=None,
                                explanation=(
                                    f"Practical hours for {subj.code} (Section {sec.name}): "
                                    f"scheduled {actual_p}h vs required {subj.weekly_practical_hours}h."
                                ),
                            )
                        )

    return conflicts
