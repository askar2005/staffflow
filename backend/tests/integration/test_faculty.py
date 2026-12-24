from fastapi.testclient import TestClient

from app.models.user import User
from tests.conftest import auth_headers


def test_faculty_provision_edit_filter_and_deactivation(
    client: TestClient,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    headers = auth_headers(hod_user)
    dept_id = str(seed_academic_context["department"].id)

    create_res = client.post(
        "/api/v1/faculty",
        headers=headers,
        json={
            "staff_id": "fac-205",
            "full_name": "Dr. Kavitha Rao",
            "email": "kavitha.rao@staffflow.edu",
            "phone": "+91-9988776655",
            "department_id": dept_id,
            "designation": "Professor",
            "employment_status": "PERMANENT",
            "max_weekly_workload": 14,
            "password": "FacultyInit@123",
            "qualifications": [
                {
                    "qualification": "Ph.D.",
                    "specialization": "Artificial Intelligence",
                    "institution": "IIT Madras",
                    "year_of_passing": 2018,
                    "is_primary": True,
                }
            ],
            "subject_eligibilities": [
                {
                    "subject_code": "cs501",
                    "subject_name": "Machine Learning",
                    "semester_number": 5,
                }
            ],
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["staff_id"] == "FAC-205"
    assert created["subject_eligibilities"][0]["subject_code"] == "CS501"
    staff_pk = created["id"]

    # Provisioned faculty can log in immediately
    fac_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "kavitha.rao@staffflow.edu",
            "password": "FacultyInit@123",
            "expected_role": "FACULTY",
        },
    )
    assert fac_login.status_code == 200
    fac_token = fac_login.json()["access_token"]

    # Faculty cannot view another faculty member's profile
    other_staff_id = str(seed_academic_context["staff"].id)
    cross_access = client.get(
        f"/api/v1/faculty/{other_staff_id}",
        headers={"Authorization": f"Bearer {fac_token}"},
    )
    assert cross_access.status_code == 403

    # Search and filter
    search_res = client.get("/api/v1/faculty?search=kavitha", headers=headers)
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1

    # Update faculty
    upd_res = client.patch(
        f"/api/v1/faculty/{staff_pk}",
        headers=headers,
        json={"max_weekly_workload": 12, "designation": "Senior Professor"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["max_weekly_workload"] == 12

    # Deactivate faculty syncs to user account and blocks login
    deact_res = client.patch(
        f"/api/v1/faculty/{staff_pk}/status",
        headers=headers,
        json={"is_active": False},
    )
    assert deact_res.status_code == 200
    assert deact_res.json()["is_active"] is False

    blocked_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "kavitha.rao@staffflow.edu",
            "password": "FacultyInit@123",
            "expected_role": "FACULTY",
        },
    )
    assert blocked_login.status_code == 403


def test_faculty_provision_without_optional_contact_and_qualifications(
    client: TestClient,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    headers = auth_headers(hod_user)
    dept_id = str(seed_academic_context["department"].id)

    create_res = client.post(
        "/api/v1/faculty",
        headers=headers,
        json={
            "staff_id": "101",
            "full_name": "Dr. P. Elamparithi",
            "department_id": dept_id,
            "designation": "HoD/CSE",
            "employment_status": "PERMANENT",
            "max_weekly_workload": 14,
            "is_active": True,
            "subject_eligibilities": [
                {
                    "subject_code": "CCS354",
                    "subject_name": "Network Security",
                    "semester_number": 6,
                }
            ],
        },
    )
    assert create_res.status_code == 201, create_res.text
    created = create_res.json()
    assert created["staff_id"] == "101"
    assert created["email"] == "101@faculty.staffflow.edu"

    list_res = client.get("/api/v1/faculty?page=1&page_size=10", headers=headers)
    assert list_res.status_code == 200, list_res.text
    assert any(item["staff_id"] == "101" for item in list_res.json()["items"])
