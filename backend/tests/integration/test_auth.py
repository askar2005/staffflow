from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User
from tests.conftest import auth_headers


def test_hod_faculty_student_login_and_me(
    client: TestClient,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    res = client.post(
        "/api/v1/auth/login",
        json={
            "email": "hod@staffflow.edu",
            "password": "HodPass@123",
            "expected_role": "HOD",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["user"]["role"] == "HOD"
    hod_token = body["access_token"]

    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {hod_token}"})
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == "hod@staffflow.edu"
    assert me_res.json()["staff_profile"] is None

    fac_res = client.post(
        "/api/v1/auth/login",
        json={
            "email": "faculty1@staffflow.edu",
            "password": "FacultyPass@123",
            "expected_role": "FACULTY",
        },
    )
    assert fac_res.status_code == 200
    fac_token = fac_res.json()["access_token"]
    fac_me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {fac_token}"})
    assert fac_me.status_code == 200
    assert fac_me.json()["staff_profile"]["staff_id"] == "FAC-101"
    assert fac_me.json()["staff_profile"]["department_code"] == "CSE"

    stu_res = client.post(
        "/api/v1/auth/login",
        json={
            "email": "student1@staffflow.edu",
            "password": "StudentPass@123",
            "expected_role": "STUDENT",
        },
    )
    assert stu_res.status_code == 200
    stu_token = stu_res.json()["access_token"]
    stu_me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {stu_token}"})
    assert stu_me.status_code == 200
    assert stu_me.json()["student_profile"]["register_number"] == "24CSE001"


def test_role_portal_mismatch_rejected(
    client: TestClient,
    seed_academic_context: dict,
) -> None:
    res = client.post(
        "/api/v1/auth/login",
        json={
            "email": "student1@staffflow.edu",
            "password": "StudentPass@123",
            "expected_role": "HOD",
        },
    )
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "FORBIDDEN"


def test_invalid_credentials_and_inactive_account(
    client: TestClient,
    db_session: Session,
    hod_user: User,
) -> None:
    bad_res = client.post(
        "/api/v1/auth/login",
        json={"email": "hod@staffflow.edu", "password": "WrongPassword"},
    )
    assert bad_res.status_code == 401

    hod_user.is_active = False
    db_session.commit()

    deactivated_res = client.post(
        "/api/v1/auth/login",
        json={"email": "hod@staffflow.edu", "password": "HodPass@123"},
    )
    assert deactivated_res.status_code == 403

    me_res = client.get("/api/v1/auth/me", headers=auth_headers(hod_user))
    assert me_res.status_code == 403


def test_self_registration_for_all_roles_and_strict_login(
    client: TestClient,
    hod_user: User,
) -> None:
    # HOD self-registration creates department if new and logs in only with created credentials
    hod_reg = client.post(
        "/api/v1/auth/register",
        json={
            "role": "HOD",
            "full_name": "Askar Ali",
            "email": "askar.hod@staffflow.edu",
            "password": "MyHodPass@123",
            "department_name": "Computer Science",
        },
    )
    assert hod_reg.status_code == 201
    assert hod_reg.json()["user"]["role"] == "HOD"

    # Public departments list now exposes Computer Science
    depts_res = client.get("/api/v1/auth/departments")
    assert depts_res.status_code == 200
    dept_id = depts_res.json()[0]["id"]

    # Wrong password rejected
    bad_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "askar.hod@staffflow.edu",
            "password": "WrongPassword!",
            "expected_role": "HOD",
        },
    )
    assert bad_login.status_code == 401

    # Exact created credentials succeed
    ok_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "askar.hod@staffflow.edu",
            "password": "MyHodPass@123",
            "expected_role": "HOD",
        },
    )
    assert ok_login.status_code == 200

    # Faculty self-registration
    fac_reg = client.post(
        "/api/v1/auth/register",
        json={
            "role": "FACULTY",
            "full_name": "Priya Nair",
            "email": "priya.staff@staffflow.edu",
            "password": "MyStaffPass@123",
            "department_id": dept_id,
        },
    )
    assert fac_reg.status_code == 201
    fac_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "priya.staff@staffflow.edu",
            "password": "MyStaffPass@123",
            "expected_role": "FACULTY",
        },
    )
    assert fac_login.status_code == 200

    # Student self-registration requires section and creates academic placement
    stu_missing_sec = client.post(
        "/api/v1/auth/register",
        json={
            "role": "STUDENT",
            "full_name": "Karthik R",
            "email": "karthik.stu@staffflow.edu",
            "password": "MyStudentPass@123",
            "department_id": dept_id,
        },
    )
    assert stu_missing_sec.status_code == 422

    stu_reg = client.post(
        "/api/v1/auth/register",
        json={
            "role": "STUDENT",
            "full_name": "Karthik R",
            "email": "karthik.stu@staffflow.edu",
            "password": "MyStudentPass@123",
            "department_id": dept_id,
            "section": "b",
        },
    )
    assert stu_reg.status_code == 201
    stu_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "karthik.stu@staffflow.edu",
            "password": "MyStudentPass@123",
            "expected_role": "STUDENT",
        },
    )
    assert stu_login.status_code == 200
    stu_me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {stu_login.json()['access_token']}"},
    )
    assert stu_me.status_code == 200
    assert stu_me.json()["student_profile"]["section"] == "B"

    # Duplicate email rejected
    dup_reg = client.post(
        "/api/v1/auth/register",
        json={
            "role": "FACULTY",
            "full_name": "Dup User",
            "email": "priya.staff@staffflow.edu",
            "password": "AnotherPass@123",
            "department_id": dept_id,
        },
    )
    assert dup_reg.status_code == 409

    logout_res = client.post("/api/v1/auth/logout", headers=auth_headers(hod_user))
    assert logout_res.status_code == 200
    assert logout_res.json()["message"] == "Signed out successfully."
