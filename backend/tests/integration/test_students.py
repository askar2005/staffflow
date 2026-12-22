from fastapi.testclient import TestClient

from app.models.user import User
from tests.conftest import auth_headers


def test_student_crud_duplicate_detection_and_rbac(
    client: TestClient,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    headers = auth_headers(hod_user)
    dept_id = str(seed_academic_context["department"].id)
    ay_id = str(seed_academic_context["academic_year"].id)
    sem_id = str(seed_academic_context["semester"].id)

    create_res = client.post(
        "/api/v1/students",
        headers=headers,
        json={
            "register_number": "24cse002",
            "full_name": "Arjun Menon",
            "email": "arjun.menon@staffflow.edu",
            "phone": "+91-9811223344",
            "department_id": dept_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "current_year": 2,
            "section": "b",
            "admission_year": 2024,
            "password": "StudentInit@123",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["register_number"] == "24CSE002"
    assert created["section"] == "B"
    student_pk = created["id"]

    # Duplicate register number blocked
    dup_res = client.post(
        "/api/v1/students",
        headers=headers,
        json={
            "register_number": "24CSE002",
            "full_name": "Another Student",
            "email": "other@staffflow.edu",
            "phone": "+91-9800000000",
            "department_id": dept_id,
            "academic_year_id": ay_id,
            "semester_id": sem_id,
            "current_year": 2,
            "section": "A",
            "admission_year": 2024,
            "password": "StudentInit@123",
        },
    )
    assert dup_res.status_code == 409

    # Student cannot view another student's profile
    other_student_id = str(seed_academic_context["student"].id)
    stu_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "arjun.menon@staffflow.edu",
            "password": "StudentInit@123",
            "expected_role": "STUDENT",
        },
    )
    assert stu_login.status_code == 200
    stu_token = stu_login.json()["access_token"]

    cross_access = client.get(
        f"/api/v1/students/{other_student_id}",
        headers={"Authorization": f"Bearer {stu_token}"},
    )
    assert cross_access.status_code == 403

    # Deactivate student syncs to user account
    deact_res = client.patch(
        f"/api/v1/students/{student_pk}/status",
        headers=headers,
        json={"is_active": False},
    )
    assert deact_res.status_code == 200
    assert deact_res.json()["is_active"] is False


def test_student_csv_import_and_duplicate_detection(
    client: TestClient,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    headers = auth_headers(hod_user)

    # Atomic mode rejects entire batch when duplicate register number exists (DB or in-file)
    bad_csv = "\n".join(
        [
            "register_number,full_name,email,phone,department_code,academic_year,semester_number,current_year,section,admission_year",
            "24CSE001,Dup DB,dupdb@staffflow.edu,9876500001,CSE,2026-2027,3,2,A,2024",
            "24CSE010,Valid One,valid10@staffflow.edu,9876500010,CSE,2026-2027,3,2,A,2024",
            "24CSE010,Dup File,dupfile@staffflow.edu,9876500011,CSE,2026-2027,3,2,A,2024",
        ]
    )
    atomic_res = client.post(
        "/api/v1/students/import-csv",
        headers=headers,
        json={
            "csv_content": bad_csv,
            "default_password": "StudentBatch@123",
            "skip_invalid": False,
        },
    )
    assert atomic_res.status_code == 200
    atomic_body = atomic_res.json()
    assert atomic_body["imported_count"] == 0
    assert atomic_body["failed_count"] == 2

    # Skip invalid mode imports valid rows and reports duplicates
    skip_res = client.post(
        "/api/v1/students/import-csv",
        headers=headers,
        json={
            "csv_content": bad_csv,
            "default_password": "StudentBatch@123",
            "skip_invalid": True,
        },
    )
    assert skip_res.status_code == 200
    skip_body = skip_res.json()
    assert skip_body["imported_count"] == 1
    assert skip_body["failed_count"] == 2
