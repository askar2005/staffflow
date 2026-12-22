from __future__ import annotations

from datetime import time

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    BreakConfiguration,
    BreakType,
    EmploymentStatus,
    LaboratoryDetails,
    PeriodConfiguration,
    PeriodType,
    Room,
    RoomType,
    Section,
    Staff,
    StaffSubjectEligibility,
    StaffWorkloadConfiguration,
    Subject,
    SubjectLabConfiguration,
    SubjectType,
    User,
    UserRole,
    WorkingDay,
)
from tests.conftest import auth_headers


def _setup_cse_phase3_scenario(db: Session, ctx: dict, hod_user: User) -> dict:
    dept = ctx["department"]
    ay = ctx["academic_year"]
    sem = ctx["semester"]
    staff1: Staff = ctx["staff"]

    # Add second faculty member for realistic multi-section CSE schedule
    fac2_user = User(
        email="faculty2@staffflow.edu",
        full_name="Dr. Kavitha Iyer",
        password_hash=hash_password("FacultyPass@123"),
        role=UserRole.FACULTY,
        is_active=True,
    )
    db.add(fac2_user)
    db.flush()

    staff2 = Staff(
        user_id=fac2_user.id,
        department_id=dept.id,
        staff_id="FAC-102",
        full_name="Dr. Kavitha Iyer",
        email="faculty2@staffflow.edu",
        phone="+91-9876543211",
        designation="Professor",
        employment_status=EmploymentStatus.PERMANENT,
        max_weekly_workload=16,
        is_active=True,
    )
    db.add(staff2)
    db.flush()

    # Workload configs
    db.add_all(
        [
            StaffWorkloadConfiguration(
                staff_id=staff1.id,
                max_weekly_hours=16,
                min_weekly_hours=4,
                max_consecutive_periods=3,
                preferred_working_days=[1, 2, 3, 4, 5],
                is_active=True,
            ),
            StaffWorkloadConfiguration(
                staff_id=staff2.id,
                max_weekly_hours=16,
                min_weekly_hours=4,
                max_consecutive_periods=3,
                preferred_working_days=[1, 2, 3, 4, 5],
                is_active=True,
            ),
        ]
    )

    # Working days Mon-Fri with 6 periods + breaks after P2 & P4
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    slot_times = [
        (1, time(9, 0), time(9, 50)),
        (2, time(9, 50), time(10, 40)),
        (3, time(11, 0), time(11, 50)),
        (4, time(11, 50), time(12, 40)),
        (5, time(13, 30), time(14, 20)),
        (6, time(14, 20), time(15, 10)),
    ]
    for dow in range(1, 7):
        wd = WorkingDay(
            academic_year_id=ay.id,
            semester_id=sem.id,
            day_of_week=dow,
            day_name=day_names[dow - 1],
            is_working=(dow <= 5),
        )
        db.add(wd)
        db.flush()
        if dow <= 5:
            for p_num, st, et in slot_times:
                db.add(
                    PeriodConfiguration(
                        academic_year_id=ay.id,
                        semester_id=sem.id,
                        working_day_id=wd.id,
                        period_number=p_num,
                        start_time=st,
                        end_time=et,
                        duration_minutes=50,
                        period_type=PeriodType.TEACHING,
                        is_active=True,
                    )
                )
            db.add_all(
                [
                    BreakConfiguration(
                        academic_year_id=ay.id,
                        semester_id=sem.id,
                        working_day_id=wd.id,
                        name="Tea Break",
                        break_type=BreakType.TEA_BREAK,
                        after_period_number=2,
                        start_time=time(10, 40),
                        end_time=time(11, 0),
                        duration_minutes=20,
                        is_active=True,
                    ),
                    BreakConfiguration(
                        academic_year_id=ay.id,
                        semester_id=sem.id,
                        working_day_id=wd.id,
                        name="Lunch Break",
                        break_type=BreakType.LUNCH_BREAK,
                        after_period_number=4,
                        start_time=time(12, 40),
                        end_time=time(13, 30),
                        duration_minutes=50,
                        is_active=True,
                    ),
                ]
            )

    # Sections: Year 2 A (28), Year 2 B (29), Year 3 A (40)
    sec2a = Section(
        department_id=dept.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        year_of_study=2,
        name="A",
        student_strength=28,
        max_capacity=60,
        is_active=True,
    )
    sec2b = Section(
        department_id=dept.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        year_of_study=2,
        name="B",
        student_strength=29,
        max_capacity=60,
        is_active=True,
    )
    sec3a = Section(
        department_id=dept.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        year_of_study=3,
        name="A",
        student_strength=40,
        max_capacity=60,
        is_active=True,
    )
    db.add_all([sec2a, sec2b, sec3a])
    db.flush()

    # Subjects
    sub_os = Subject(
        department_id=dept.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        year_of_study=2,
        code="CS301",
        name="Operating Systems",
        subject_type=SubjectType.THEORY,
        weekly_theory_hours=3,
        weekly_practical_hours=0,
        total_weekly_hours=3,
        total_semester_hours=45,
        credits=3.0,
        required_room_type=RoomType.CLASSROOM,
        is_active=True,
    )
    sub_os_lab = Subject(
        department_id=dept.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        year_of_study=2,
        code="CS311",
        name="OS Combined Lab",
        subject_type=SubjectType.PRACTICAL,
        weekly_theory_hours=0,
        weekly_practical_hours=2,
        total_weekly_hours=2,
        total_semester_hours=30,
        credits=1.5,
        required_room_type=RoomType.COMPUTER_LAB,
        is_active=True,
    )
    sub_cn = Subject(
        department_id=dept.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        year_of_study=3,
        code="CS501",
        name="Computer Networks",
        subject_type=SubjectType.THEORY,
        weekly_theory_hours=3,
        weekly_practical_hours=0,
        total_weekly_hours=3,
        total_semester_hours=45,
        credits=3.0,
        required_room_type=RoomType.CLASSROOM,
        is_active=True,
    )
    db.add_all([sub_os, sub_os_lab, sub_cn])
    db.flush()

    db.add(
        SubjectLabConfiguration(
            subject_id=sub_os_lab.id,
            lab_duration_minutes=100,
            consecutive_periods=2,
            required_lab_type=RoomType.COMPUTER_LAB,
            required_lab_capacity=60,
            batch_count=1,
            allow_combined_sections=True,
            min_combined_sections=2,
            max_combined_sections=2,
        )
    )

    # Rooms & Lab
    r101 = Room(
        code="CSE-101",
        name="CSE Hall 101",
        room_type=RoomType.CLASSROOM,
        building_name="Academic Block A",
        floor="1",
        capacity=65,
        is_active=True,
    )
    r102 = Room(
        code="CSE-102",
        name="CSE Hall 102",
        room_type=RoomType.CLASSROOM,
        building_name="Academic Block A",
        floor="1",
        capacity=65,
        is_active=True,
    )
    lab1 = Room(
        code="CSE-LAB-1",
        name="CSE Programming Lab",
        room_type=RoomType.COMPUTER_LAB,
        building_name="Lab Block",
        floor="2",
        capacity=60,
        is_active=True,
    )
    db.add_all([r101, r102, lab1])
    db.flush()
    db.add(
        LaboratoryDetails(
            room_id=lab1.id,
            lab_type="COMPUTER_LAB",
            computer_count=60,
            max_student_capacity=60,
            is_active=True,
        )
    )

    # Set HOD verification on CS301 and add verified eligibilities for CS311 and CS501
    for elig in staff1.subject_eligibilities:
        if elig.subject_code == "CS301":
            elig.subject_id = sub_os.id
            elig.hod_verified = True
            elig.verified_by_user_id = hod_user.id

    db.add_all(
        [
            StaffSubjectEligibility(
                staff_id=staff1.id,
                subject_id=sub_os_lab.id,
                subject_code=sub_os_lab.code,
                subject_name=sub_os_lab.name,
                semester_number=sem.number,
                eligibility_status="ELIGIBLE",
                hod_verified=True,
                verified_by_user_id=hod_user.id,
            ),
            StaffSubjectEligibility(
                staff_id=staff2.id,
                subject_id=sub_os.id,
                subject_code=sub_os.code,
                subject_name=sub_os.name,
                semester_number=sem.number,
                eligibility_status="ELIGIBLE",
                hod_verified=True,
                verified_by_user_id=hod_user.id,
            ),
            StaffSubjectEligibility(
                staff_id=staff2.id,
                subject_id=sub_cn.id,
                subject_code=sub_cn.code,
                subject_name=sub_cn.name,
                semester_number=sem.number,
                eligibility_status="ELIGIBLE",
                hod_verified=True,
                verified_by_user_id=hod_user.id,
            ),
        ]
    )
    db.commit()
    return {
        "staff1": staff1,
        "staff2": staff2,
        "sections": [sec2a, sec2b, sec3a],
        "subjects": [sub_os, sub_os_lab, sub_cn],
        "rooms": [r101, r102, lab1],
    }


def test_phase3_end_to_end_generation_editing_validation_and_publishing(
    client: TestClient,
    db_session: Session,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    setup = _setup_cse_phase3_scenario(db_session, seed_academic_context, hod_user)
    headers_hod = auth_headers(hod_user)
    headers_fac = auth_headers(seed_academic_context["faculty_user"])
    headers_stu = auth_headers(seed_academic_context["student_user"])

    ay = seed_academic_context["academic_year"]
    sem = seed_academic_context["semester"]
    sec2a, sec2b, sec3a = setup["sections"]
    r101, _, _ = setup["rooms"]
    staff1 = setup["staff1"]
    section_ids = [str(sec2a.id), str(sec2b.id), str(sec3a.id)]

    # 1. RBAC checks: Faculty and Student cannot call HOD timetable generation/readiness
    for forbidden_headers in (headers_fac, headers_stu):
        res_r = client.post(
            "/api/v1/timetables/readiness",
            json={
                "academic_year_id": str(ay.id),
                "semester_id": str(sem.id),
                "section_ids": section_ids,
            },
            headers=forbidden_headers,
        )
        assert res_r.status_code == 403

    # 2. Readiness check passes
    readiness = client.post(
        "/api/v1/timetables/readiness",
        json={
            "academic_year_id": str(ay.id),
            "semester_id": str(sem.id),
            "section_ids": section_ids,
        },
        headers=headers_hod,
    )
    assert readiness.status_code == 200
    r_data = readiness.json()
    assert r_data["is_ready"] is True, r_data["issues"]
    assert r_data["sections_count"] == 3

    # 3. Generate timetable synchronously in test
    gen_res = client.post(
        "/api/v1/timetables/generate?run_sync=true",
        json={
            "name": "CSE Sem 3 Master Draft",
            "academic_year_id": str(ay.id),
            "semester_id": str(sem.id),
            "section_ids": section_ids,
        },
        headers=headers_hod,
    )
    assert gen_res.status_code == 202
    job_data = gen_res.json()
    assert job_data["status"] == "COMPLETED"
    tt_id = job_data["timetable_id"]
    assert tt_id is not None

    # 4. Inspect detail & verify combined lab allocated cleanly
    detail_res = client.get(f"/api/v1/timetables/{tt_id}", headers=headers_hod)
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["is_valid"] is True
    assert detail["conflict_count"] == 0
    assert detail["feasibility_status"] in ("FULLY_VALID", "VALID_SUBOPTIMAL")

    lab_sessions = [s for s in detail["sessions"] if s["subject_code"] == "CS311"]
    assert len(lab_sessions) == 1
    assert lab_sessions[0]["is_combined_lab"] is True
    assert len(lab_sessions[0]["sections"]) == 2
    assert lab_sessions[0]["duration_periods"] == 2

    # 5. Section, Staff, and Room grid views agree on same allocation records
    sec_grid = client.get(
        f"/api/v1/timetables/{tt_id}/sections/{sec2a.id}",
        headers=headers_hod,
    )
    assert sec_grid.status_code == 200
    assert sec_grid.json()["total_scheduled_hours"] == 5  # 3 OS + 2 OS Lab

    staff_grid = client.get(
        f"/api/v1/timetables/{tt_id}/staff/{staff1.id}",
        headers=headers_hod,
    )
    assert staff_grid.status_code == 200
    assert staff_grid.json()["workload"]["assigned_hours"] >= 2

    all_wl = client.get(f"/api/v1/timetables/{tt_id}/staff", headers=headers_hod)
    assert all_wl.status_code == 200
    assert len(all_wl.json()) == 2

    room_grid = client.get(
        f"/api/v1/timetables/{tt_id}/rooms/{r101.id}",
        headers=headers_hod,
    )
    assert room_grid.status_code == 200
    assert room_grid.json()["room_code"] == "CSE-101"

    # 6. Manual Edit: invalid collision rejected (409), valid alternative accepted (200)
    theory_sessions = [s for s in detail["sessions"] if s["session_type"] == "THEORY"]
    s0 = theory_sessions[0]
    s1 = theory_sessions[1]

    # Force collision by moving s0 onto s1's exact day/period/staff/room
    bad_edit = client.put(
        f"/api/v1/timetables/{tt_id}/sessions/{s0['id']}",
        json={
            "day_of_week": s1["day_of_week"],
            "start_period_number": s1["start_period_number"],
            "staff_id": s1["staff_id"],
            "room_id": s1["room_id"],
        },
        headers=headers_hod,
    )
    assert bad_edit.status_code == 409

    # Suggest alternatives and apply first alternative
    alts_res = client.get(
        f"/api/v1/timetables/{tt_id}/sessions/{s0['id']}/alternatives",
        headers=headers_hod,
    )
    assert alts_res.status_code == 200
    alts = alts_res.json()
    assert len(alts) > 0
    alt = alts[0]

    good_edit = client.put(
        f"/api/v1/timetables/{tt_id}/sessions/{s0['id']}",
        json={
            "day_of_week": alt["day_of_week"],
            "start_period_number": alt["start_period_number"],
            "staff_id": alt["staff_id"],
            "room_id": alt["room_id"],
            "notes": "Moved via verified alternative",
        },
        headers=headers_hod,
    )
    assert good_edit.status_code == 200
    assert good_edit.json()["notes"] == "Moved via verified alternative"

    # 7. Lock session & regenerate preserving lock
    lock_res = client.post(
        f"/api/v1/timetables/{tt_id}/sessions/{lab_sessions[0]['id']}/lock",
        headers=headers_hod,
    )
    assert lock_res.status_code == 200
    assert lock_res.json()["is_locked"] is True

    regen_res = client.post(
        "/api/v1/timetables/generate?run_sync=true",
        json={
            "name": "CSE Sem 3 Master Draft v2",
            "academic_year_id": str(ay.id),
            "semester_id": str(sem.id),
            "section_ids": section_ids,
            "source_timetable_id": tt_id,
            "preserve_locked_sessions": True,
        },
        headers=headers_hod,
    )
    assert regen_res.status_code == 202
    tt2_id = regen_res.json()["timetable_id"]
    tt2_detail = client.get(f"/api/v1/timetables/{tt2_id}", headers=headers_hod).json()
    assert tt2_detail["generation_metrics"]["locked_sessions_preserved"] == 1
    preserved_lab = [s for s in tt2_detail["sessions"] if s["subject_code"] == "CS311"][0]
    assert preserved_lab["is_locked"] is True
    assert preserved_lab["day_of_week"] == lab_sessions[0]["day_of_week"]
    assert preserved_lab["start_period_number"] == lab_sessions[0]["start_period_number"]

    # 8. Version history & restore on tt1 before publishing
    vers_res = client.get(f"/api/v1/timetables/{tt_id}/versions", headers=headers_hod)
    assert vers_res.status_code == 200
    versions = vers_res.json()
    assert len(versions) >= 2
    v1_id = [v for v in versions if v["version_number"] == 1][0]["id"]
    restore_res = client.post(
        f"/api/v1/timetables/{tt_id}/versions/{v1_id}/restore",
        headers=headers_hod,
    )
    assert restore_res.status_code == 200
    assert restore_res.json()["current_version_number"] >= 3

    # 9. Cannot publish before approval
    pub_early = client.post(f"/api/v1/timetables/{tt_id}/publish", headers=headers_hod)
    assert pub_early.status_code == 400

    # Approve & publish tt1
    app_res = client.post(f"/api/v1/timetables/{tt_id}/approve", headers=headers_hod)
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "APPROVED"

    pub_res = client.post(f"/api/v1/timetables/{tt_id}/publish", headers=headers_hod)
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "PUBLISHED"

    # Cannot edit a published timetable directly
    edit_pub = client.put(
        f"/api/v1/timetables/{tt_id}/sessions/{s0['id']}",
        json={
            "day_of_week": alt["day_of_week"],
            "start_period_number": alt["start_period_number"],
            "staff_id": alt["staff_id"],
            "room_id": alt["room_id"],
        },
        headers=headers_hod,
    )
    assert edit_pub.status_code == 400

    # Publishing tt2 archives tt1 without deleting/overwriting it
    client.post(f"/api/v1/timetables/{tt2_id}/approve", headers=headers_hod)
    pub2 = client.post(f"/api/v1/timetables/{tt2_id}/publish", headers=headers_hod)
    assert pub2.status_code == 200
    tt1_after = client.get(f"/api/v1/timetables/{tt_id}", headers=headers_hod).json()
    assert tt1_after["status"] == "ARCHIVED"

    # 10. Faculty & Student read-only published views work cleanly
    fac_pub = client.get("/api/v1/timetables/published/my-faculty", headers=headers_fac)
    assert fac_pub.status_code == 200
    assert fac_pub.json()["workload"]["assigned_hours"] >= 2

    stu_pub = client.get("/api/v1/timetables/published/my-section", headers=headers_stu)
    assert stu_pub.status_code == 200
    assert stu_pub.json()["total_scheduled_hours"] == 5


def test_phase3_swap_readiness_failures_and_incomplete_approval_guard(
    client: TestClient,
    db_session: Session,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    setup = _setup_cse_phase3_scenario(db_session, seed_academic_context, hod_user)
    headers_hod = auth_headers(hod_user)
    ay = seed_academic_context["academic_year"]
    sem = seed_academic_context["semester"]
    sec2a, sec2b, sec3a = setup["sections"]
    section_ids = [str(sec2a.id), str(sec2b.id), str(sec3a.id)]

    # Generate valid timetable first
    gen_res = client.post(
        "/api/v1/timetables/generate?run_sync=true",
        json={
            "name": "Swap Guard Timetable",
            "academic_year_id": str(ay.id),
            "semester_id": str(sem.id),
            "section_ids": section_ids,
        },
        headers=headers_hod,
    )
    assert gen_res.status_code == 202
    tt_id = gen_res.json()["timetable_id"]
    detail = client.get(f"/api/v1/timetables/{tt_id}", headers=headers_hod).json()

    # Try swapping theory (duration=1) with practical (duration=2) -> 400
    t_sess = [s for s in detail["sessions"] if s["duration_periods"] == 1]
    p_sess = [s for s in detail["sessions"] if s["duration_periods"] == 2][0]
    bad_dur_swap = client.post(
        f"/api/v1/timetables/{tt_id}/sessions/swap",
        json={"session_id_a": t_sess[0]["id"], "session_id_b": p_sess["id"]},
        headers=headers_hod,
    )
    assert bad_dur_swap.status_code == 400

    # Swap two theory sessions of the same section (different subjects, same duration)
    sec2a_theory = [
        s for s in t_sess if any(sec["section_id"] == str(sec2a.id) for sec in s["sections"])
    ]
    if len(sec2a_theory) >= 2:
        sa, sb = sec2a_theory[0], sec2a_theory[1]
        swap_res = client.post(
            f"/api/v1/timetables/{tt_id}/sessions/swap",
            json={"session_id_a": sa["id"], "session_id_b": sb["id"]},
            headers=headers_hod,
        )
        assert swap_res.status_code in (200, 409)

    # Remove verification for CS501 -> Readiness check catches missing verified staff
    sub_cn = setup["subjects"][2]
    for elig in db_session.query(StaffSubjectEligibility).all():
        if elig.subject_id == sub_cn.id:
            elig.hod_verified = False
    db_session.commit()

    readiness_fail = client.post(
        "/api/v1/timetables/readiness",
        json={
            "academic_year_id": str(ay.id),
            "semester_id": str(sem.id),
            "section_ids": section_ids,
        },
        headers=headers_hod,
    )
    assert readiness_fail.status_code == 200
    rf = readiness_fail.json()
    assert rf["is_ready"] is False
    assert any(i["code"] == "MISSING_VERIFIED_STAFF" for i in rf["issues"])

    # Generating now yields INFEASIBLE timetable that cannot be approved
    inf_res = client.post(
        "/api/v1/timetables/generate?run_sync=true",
        json={
            "name": "Infeasible Draft",
            "academic_year_id": str(ay.id),
            "semester_id": str(sem.id),
            "section_ids": section_ids,
        },
        headers=headers_hod,
    )
    assert inf_res.status_code == 202
    inf_tt_id = inf_res.json()["timetable_id"]
    approve_fail = client.post(
        f"/api/v1/timetables/{inf_tt_id}/approve", headers=headers_hod
    )
    assert approve_fail.status_code in (400, 409)
