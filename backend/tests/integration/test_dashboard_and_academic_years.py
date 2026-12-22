from fastapi.testclient import TestClient

from app.models.user import User
from tests.conftest import auth_headers


def test_hod_dashboard_empty_and_populated_counts(
    client: TestClient,
    hod_user: User,
) -> None:
    empty_res = client.get("/api/v1/dashboard/hod", headers=auth_headers(hod_user))
    assert empty_res.status_code == 200
    data = empty_res.json()
    assert data["total_departments"] == 0
    assert data["total_faculty"] == 0
    assert data["total_students"] == 0
    assert data["active_academic_year"] is None
    assert data["department_overview"] == []


def test_hod_dashboard_with_seeded_data_and_rbac(
    client: TestClient,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    hod_res = client.get("/api/v1/dashboard/hod", headers=auth_headers(hod_user))
    assert hod_res.status_code == 200
    body = hod_res.json()
    assert body["total_departments"] == 1
    assert body["total_faculty"] == 1
    assert body["total_students"] == 1
    assert body["active_academic_year"]["name"] == "2026-2027"
    assert body["department_overview"][0]["code"] == "CSE"

    # Faculty & student blocked from HOD dashboard
    fac_forbidden = client.get(
        "/api/v1/dashboard/hod",
        headers=auth_headers(seed_academic_context["faculty_user"]),
    )
    assert fac_forbidden.status_code == 403

    stu_forbidden = client.get(
        "/api/v1/dashboard/hod",
        headers=auth_headers(seed_academic_context["student_user"]),
    )
    assert stu_forbidden.status_code == 403


def test_role_dashboards_and_academic_year_lifecycle(
    client: TestClient,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    fac_res = client.get(
        "/api/v1/dashboard/faculty",
        headers=auth_headers(seed_academic_context["faculty_user"]),
    )
    assert fac_res.status_code == 200
    assert fac_res.json()["profile"]["staff_id"] == "FAC-101"

    stu_res = client.get(
        "/api/v1/dashboard/student",
        headers=auth_headers(seed_academic_context["student_user"]),
    )
    assert stu_res.status_code == 200
    assert stu_res.json()["profile"]["register_number"] == "24CSE001"

    create_ay = client.post(
        "/api/v1/academic-years",
        headers=auth_headers(hod_user),
        json={
            "name": "2027-2028",
            "start_date": "2027-07-01",
            "end_date": "2028-05-31",
            "is_active": True,
            "semester_count": 2,
        },
    )
    assert create_ay.status_code == 201
    created_ay = create_ay.json()
    assert created_ay["is_active"] is True
    assert len(created_ay["semesters"]) == 2
