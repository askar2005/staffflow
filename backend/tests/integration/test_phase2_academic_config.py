from fastapi.testclient import TestClient

from app.models.user import User
from tests.conftest import auth_headers


def test_academic_year_and_semester_crud_and_validations(
    client: TestClient,
    hod_user: User,
) -> None:
    headers = auth_headers(hod_user)

    # Create first academic year marked current
    ay1 = client.post(
        "/api/v1/academic-years",
        headers=headers,
        json={
            "name": "2026-2027",
            "start_date": "2026-07-01",
            "end_date": "2027-05-31",
            "is_active": True,
            "is_current": True,
            "semester_count": 0,
        },
    )
    assert ay1.status_code == 201
    ay1_id = ay1.json()["id"]
    assert ay1.json()["is_current"] is True

    # Reject duplicate name
    dup_ay = client.post(
        "/api/v1/academic-years",
        headers=headers,
        json={
            "name": "2026-2027",
            "start_date": "2027-06-01",
            "end_date": "2028-05-31",
        },
    )
    assert dup_ay.status_code == 409

    # Reject invalid date range
    bad_dates = client.post(
        "/api/v1/academic-years",
        headers=headers,
        json={
            "name": "2028-2029",
            "start_date": "2028-07-01",
            "end_date": "2028-06-01",
        },
    )
    assert bad_dates.status_code == 422

    # Create second non-overlapping academic year marked current -> clears first
    ay2 = client.post(
        "/api/v1/academic-years",
        headers=headers,
        json={
            "name": "2027-2028",
            "start_date": "2027-07-01",
            "end_date": "2028-05-31",
            "is_active": True,
            "is_current": True,
            "semester_count": 0,
        },
    )
    assert ay2.status_code == 201
    ay2_id = ay2.json()["id"]

    ay1_check = client.get(f"/api/v1/academic-years/{ay1_id}", headers=headers)
    assert ay1_check.json()["is_current"] is False

    # Create semester inside ay1
    sem1 = client.post(
        "/api/v1/semesters",
        headers=headers,
        json={
            "academic_year_id": ay1_id,
            "number": 1,
            "name": "Semester 1",
            "start_date": "2026-07-01",
            "end_date": "2026-11-30",
            "is_active": True,
        },
    )
    assert sem1.status_code == 201

    # Reject duplicate semester number in same academic year
    dup_sem = client.post(
        "/api/v1/semesters",
        headers=headers,
        json={
            "academic_year_id": ay1_id,
            "number": 1,
            "name": "Duplicate Sem 1",
        },
    )
    assert dup_sem.status_code == 409

    # Reject semester dates outside academic year
    out_of_range_sem = client.post(
        "/api/v1/semesters",
        headers=headers,
        json={
            "academic_year_id": ay1_id,
            "number": 2,
            "name": "Semester 2",
            "start_date": "2027-01-01",
            "end_date": "2027-07-15",
        },
    )
    assert out_of_range_sem.status_code == 400

    # Delete unused ay2 succeeds
    del_ay2 = client.delete(f"/api/v1/academic-years/{ay2_id}", headers=headers)
    assert del_ay2.status_code == 200

    # Delete ay1 blocked because sem1 exists
    del_ay1 = client.delete(f"/api/v1/academic-years/{ay1_id}", headers=headers)
    assert del_ay1.status_code == 409


def test_sections_and_working_days_periods_preview(
    client: TestClient,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    headers = auth_headers(hod_user)
    dept_id = str(seed_academic_context["department"].id)
    ay_id = str(seed_academic_context["academic_year"].id)
    sem_id = str(seed_academic_context["semester"].id)

    # Create valid section
    sec = client.post(
        "/api/v1/sections",
        headers=headers,
        json={
            "department_id": dept_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "year_of_study": 2,
            "name": "b",
            "student_strength": 54,
            "max_capacity": 60,
        },
    )
    assert sec.status_code == 201
    assert sec.json()["name"] == "B"

    # Reject duplicate section
    dup_sec = client.post(
        "/api/v1/sections",
        headers=headers,
        json={
            "department_id": dept_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "year_of_study": 2,
            "name": "B",
            "student_strength": 50,
            "max_capacity": 60,
        },
    )
    assert dup_sec.status_code == 409

    # Reject student strength exceeding capacity
    over_cap = client.post(
        "/api/v1/sections",
        headers=headers,
        json={
            "department_id": dept_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "year_of_study": 2,
            "name": "C",
            "student_strength": 65,
            "max_capacity": 60,
        },
    )
    assert over_cap.status_code == 422

    # Default config & preview
    cfg = client.get(f"/api/v1/academic-config?academic_year_id={ay_id}", headers=headers)
    assert cfg.status_code == 200
    assert cfg.json()["is_configured"] is False
    assert len(cfg.json()["working_days"]) == 6

    # Reject overlapping periods
    bad_cfg = client.put(
        "/api/v1/academic-config",
        headers=headers,
        json={
            "academic_year_id": ay_id,
            "working_days": [
                {
                    "day_of_week": 1,
                    "day_name": "Monday",
                    "is_working": True,
                    "periods": [
                        {
                            "period_number": 1,
                            "start_time": "09:00:00",
                            "end_time": "10:00:00",
                            "period_type": "TEACHING",
                            "is_active": True,
                        },
                        {
                            "period_number": 2,
                            "start_time": "09:45:00",
                            "end_time": "10:45:00",
                            "period_type": "TEACHING",
                            "is_active": True,
                        },
                    ],
                    "breaks": [],
                }
            ],
        },
    )
    assert bad_cfg.status_code == 400

    # Reject invalid break duration (end <= start)
    bad_brk = client.put(
        "/api/v1/academic-config",
        headers=headers,
        json={
            "academic_year_id": ay_id,
            "working_days": [
                {
                    "day_of_week": 1,
                    "day_name": "Monday",
                    "is_working": True,
                    "periods": [
                        {
                            "period_number": 1,
                            "start_time": "09:00:00",
                            "end_time": "09:50:00",
                            "period_type": "TEACHING",
                            "is_active": True,
                        }
                    ],
                    "breaks": [
                        {
                            "name": "Tea",
                            "break_type": "TEA_BREAK",
                            "after_period_number": 1,
                            "start_time": "10:00:00",
                            "end_time": "10:00:00",
                        }
                    ],
                }
            ],
        },
    )
    assert bad_brk.status_code == 422

    # Save valid default-based configuration
    payload_days = cfg.json()["working_days"]
    save_res = client.put(
        "/api/v1/academic-config",
        headers=headers,
        json={"academic_year_id": ay_id, "working_days": payload_days},
    )
    assert save_res.status_code == 200
    assert save_res.json()["is_configured"] is True

    preview = client.get(
        f"/api/v1/academic-config/preview?academic_year_id={ay_id}", headers=headers
    )
    assert preview.status_code == 200
    assert preview.json()["total_working_days"] == 6
    assert preview.json()["teaching_periods_per_day"] == 8
    assert len(preview.json()["days"][0]["slots"]) == 11  # 8 periods + 3 breaks


def test_subjects_rooms_labs_qualifications_eligibility_workload_and_rbac(
    client: TestClient,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    headers = auth_headers(hod_user)
    dept_id = str(seed_academic_context["department"].id)
    ay_id = str(seed_academic_context["academic_year"].id)
    sem_id = str(seed_academic_context["semester"].id)
    staff_id = str(seed_academic_context["staff"].id)

    # Rooms and Laboratories
    room_res = client.post(
        "/api/v1/rooms",
        headers=headers,
        json={
            "code": "cse-101",
            "name": "CSE Lecture Hall 101",
            "room_type": "CLASSROOM",
            "building_name": "Main Block",
            "floor": "1st Floor",
            "capacity": 65,
            "facilities": ["Projector", "Smart Board"],
        },
    )
    assert room_res.status_code == 201
    assert room_res.json()["code"] == "CSE-101"

    # Reject duplicate room code
    dup_room = client.post(
        "/api/v1/rooms",
        headers=headers,
        json={
            "code": "CSE-101",
            "name": "Dup",
            "room_type": "CLASSROOM",
            "building_name": "Main",
            "floor": "1",
            "capacity": 40,
        },
    )
    assert dup_room.status_code == 409

    # Reject zero capacity
    bad_room = client.post(
        "/api/v1/rooms",
        headers=headers,
        json={
            "code": "CSE-102",
            "name": "Bad Room",
            "room_type": "CLASSROOM",
            "building_name": "Main",
            "floor": "1",
            "capacity": 0,
        },
    )
    assert bad_room.status_code == 422

    # Create laboratory
    lab_res = client.post(
        "/api/v1/labs",
        headers=headers,
        json={
            "code": "cse-lab-01",
            "name": "AI & Data Science Lab",
            "room_type": "COMPUTER_LAB",
            "building_name": "Tech Annex",
            "floor": "2nd Floor",
            "lab_type": "Computer Programming Lab",
            "computer_count": 60,
            "operating_systems": "Ubuntu 24.04 / Windows 11",
            "software_availability": ["Python 3.12", "PostgreSQL 19", "VS Code"],
            "internet_available": True,
            "installed_tools": ["Docker", "Git"],
            "max_student_capacity": 60,
            "available_facilities": ["AC", "UPS Backup", "Projector"],
            "equipment_items": [
                {
                    "equipment_name": "Workstation Desktop",
                    "quantity": 60,
                    "specification": "i7 / 32GB RAM",
                    "status": "WORKING",
                }
            ],
        },
    )
    assert lab_res.status_code == 201
    assert lab_res.json()["computer_count"] == 60

    # Subjects: Theory, Practical, Integrated
    theory_res = client.post(
        "/api/v1/subjects",
        headers=headers,
        json={
            "department_id": dept_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "year_of_study": 2,
            "code": "cs3501",
            "name": "Artificial Intelligence",
            "subject_type": "THEORY",
            "weekly_theory_hours": 4,
            "weekly_practical_hours": 0,
            "total_semester_hours": 60,
            "credits": 4.0,
            "required_room_type": "CLASSROOM",
        },
    )
    assert theory_res.status_code == 201
    theory_id = theory_res.json()["id"]

    practical_res = client.post(
        "/api/v1/subjects",
        headers=headers,
        json={
            "department_id": dept_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "year_of_study": 2,
            "code": "CS3503",
            "name": "Python Programming Lab",
            "subject_type": "PRACTICAL",
            "weekly_theory_hours": 0,
            "weekly_practical_hours": 4,
            "total_semester_hours": 60,
            "credits": 2.0,
            "required_room_type": "COMPUTER_LAB",
            "lab_configuration": {
                "lab_duration_minutes": 100,
                "consecutive_periods": 2,
                "required_lab_type": "COMPUTER_LAB",
                "required_lab_capacity": 60,
                "batch_count": 2,
                "allow_combined_sections": True,
                "min_combined_sections": 2,
                "max_combined_sections": 2,
            },
        },
    )
    assert practical_res.status_code == 201

    integrated_res = client.post(
        "/api/v1/subjects",
        headers=headers,
        json={
            "department_id": dept_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "year_of_study": 2,
            "code": "CS3502",
            "name": "Database Management Systems",
            "subject_type": "INTEGRATED",
            "weekly_theory_hours": 3,
            "weekly_practical_hours": 2,
            "total_semester_hours": 75,
            "credits": 4.0,
            "required_room_type": "COMPUTER_LAB",
            "lab_configuration": {
                "lab_duration_minutes": 100,
                "consecutive_periods": 2,
                "required_lab_type": "COMPUTER_LAB",
                "required_lab_capacity": 40,
                "batch_count": 1,
                "allow_combined_sections": False,
            },
        },
    )
    assert integrated_res.status_code == 201
    assert integrated_res.json()["total_weekly_hours"] == 5

    # Reject invalid theory subject with practical hours > 0
    bad_theory = client.post(
        "/api/v1/subjects",
        headers=headers,
        json={
            "department_id": dept_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "year_of_study": 2,
            "code": "CS3599",
            "name": "Invalid Theory",
            "subject_type": "THEORY",
            "weekly_theory_hours": 3,
            "weekly_practical_hours": 2,
            "total_semester_hours": 60,
            "credits": 3.0,
        },
    )
    assert bad_theory.status_code == 422

    # Reject lab capacity exceeding largest available lab (60)
    over_lab = client.post(
        "/api/v1/subjects",
        headers=headers,
        json={
            "department_id": dept_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "year_of_study": 2,
            "code": "CS3598",
            "name": "Oversized Lab",
            "subject_type": "PRACTICAL",
            "weekly_theory_hours": 0,
            "weekly_practical_hours": 2,
            "total_semester_hours": 30,
            "credits": 2.0,
            "required_room_type": "COMPUTER_LAB",
            "lab_configuration": {
                "lab_duration_minutes": 100,
                "consecutive_periods": 2,
                "required_lab_type": "COMPUTER_LAB",
                "required_lab_capacity": 120,
                "batch_count": 1,
                "allow_combined_sections": False,
            },
        },
    )
    assert over_lab.status_code == 400

    # Staff Qualifications CRUD + filter
    q_add = client.post(
        f"/api/v1/staff/{staff_id}/qualifications",
        headers=headers,
        json={
            "qualification": "M.Tech Artificial Intelligence",
            "degree": "M.Tech",
            "specialization": "Machine Learning",
            "institution": "NIT Trichy",
            "year_of_passing": 2016,
            "certification": "AWS Certified ML",
            "is_primary": False,
        },
    )
    assert q_add.status_code == 201
    qual_id = q_add.json()["id"]

    q_edit = client.put(
        f"/api/v1/staff/{staff_id}/qualifications/{qual_id}",
        headers=headers,
        json={"certification": "Deep Learning Specialization"},
    )
    assert q_edit.status_code == 200

    fac_filter = client.get("/api/v1/faculty?qualification=Machine", headers=headers)
    assert fac_filter.status_code == 200
    assert fac_filter.json()["total"] == 1

    q_del = client.delete(
        f"/api/v1/staff/{staff_id}/qualifications/{qual_id}",
        headers=headers,
    )
    assert q_del.status_code == 200

    # Staff Eligibility & HOD verification
    elig_res = client.post(
        "/api/v1/staff-eligibility",
        headers=headers,
        json={
            "staff_id": staff_id,
            "subject_id": theory_id,
            "eligibility_status": "ELIGIBLE",
            "qualification_basis": "Ph.D. Distributed Systems",
            "hod_verified": False,
        },
    )
    assert elig_res.status_code == 201
    elig_id = elig_res.json()["id"]
    assert elig_res.json()["is_approved_for_timetable"] is False

    # Reject duplicate mapping
    dup_elig = client.post(
        "/api/v1/staff-eligibility",
        headers=headers,
        json={"staff_id": staff_id, "subject_id": theory_id},
    )
    assert dup_elig.status_code == 409

    # Verify HOD approval
    verify_res = client.put(
        f"/api/v1/staff-eligibility/{elig_id}",
        headers=headers,
        json={"hod_verified": True},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["hod_verified"] is True
    assert verify_res.json()["is_approved_for_timetable"] is True

    # Staff Workload Configuration
    wl_bad = client.put(
        f"/api/v1/staff/{staff_id}/workload-config",
        headers=headers,
        json={"max_weekly_hours": -5},
    )
    assert wl_bad.status_code == 422

    wl_ok = client.put(
        f"/api/v1/staff/{staff_id}/workload-config",
        headers=headers,
        json={
            "max_weekly_hours": 14,
            "min_weekly_hours": 8,
            "max_consecutive_periods": 3,
            "preferred_working_days": [1, 2, 3, 4, 5],
            "is_active": True,
        },
    )
    assert wl_ok.status_code == 200
    assert wl_ok.json()["max_weekly_hours"] == 14

    # RBAC: Faculty & Student cannot modify configuration
    fac_headers = auth_headers(seed_academic_context["faculty_user"])
    stu_headers = auth_headers(seed_academic_context["student_user"])
    assert (
        client.post(
            "/api/v1/rooms",
            headers=fac_headers,
            json={
                "code": "FAC-TRY",
                "name": "Blocked",
                "room_type": "CLASSROOM",
                "building_name": "B",
                "floor": "1",
                "capacity": 30,
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/staff-eligibility",
            headers=stu_headers,
            json={"staff_id": staff_id, "subject_id": theory_id},
        ).status_code
        == 403
    )

    # Dashboard Phase 2 summary metrics
    dash = client.get("/api/v1/dashboard/hod", headers=headers)
    assert dash.status_code == 200
    dbody = dash.json()
    assert dbody["total_subjects"] == 3
    assert dbody["theory_subjects"] == 1
    assert dbody["practical_subjects"] == 1
    assert dbody["integrated_subjects"] == 1
    assert dbody["verified_eligibility_count"] == 1
    assert dbody["total_classrooms"] == 1
    assert dbody["total_laboratories"] == 1
