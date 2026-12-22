from fastapi.testclient import TestClient

from app.models.user import User
from tests.conftest import auth_headers


def test_department_crud_search_filter_pagination(
    client: TestClient,
    hod_user: User,
) -> None:
    headers = auth_headers(hod_user)

    for code, name, active in [
        ("ECE", "Electronics and Communication", True),
        ("MECH", "Mechanical Engineering", True),
        ("CIVIL", "Civil Engineering", False),
    ]:
        res = client.post(
            "/api/v1/departments",
            headers=headers,
            json={
                "code": code,
                "name": name,
                "hod_user_id": str(hod_user.id),
                "is_active": active,
            },
        )
        assert res.status_code == 201

    # Duplicate code rejected
    dup_res = client.post(
        "/api/v1/departments",
        headers=headers,
        json={"code": "ece", "name": "Duplicate ECE"},
    )
    assert dup_res.status_code == 409

    # Search & pagination
    page_res = client.get(
        "/api/v1/departments?page=1&page_size=2&is_active=true",
        headers=headers,
    )
    assert page_res.status_code == 200
    body = page_res.json()
    assert body["total"] == 2
    assert len(body["items"]) == 2

    search_res = client.get("/api/v1/departments?search=mech", headers=headers)
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1
    dept_id = search_res.json()["items"][0]["id"]

    # Update & unassign HOD
    upd_res = client.patch(
        f"/api/v1/departments/{dept_id}",
        headers=headers,
        json={"name": "Mechanical & Automation Engineering", "hod_user_id": None},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["hod_user_id"] is None

    # Delete empty department succeeds
    del_res = client.delete(f"/api/v1/departments/{dept_id}", headers=headers)
    assert del_res.status_code == 200


def test_department_delete_blocked_by_dependencies_and_rbac(
    client: TestClient,
    hod_user: User,
    seed_academic_context: dict,
) -> None:
    dept_id = seed_academic_context["department"].id

    # Faculty cannot create or delete departments
    fac_res = client.post(
        "/api/v1/departments",
        headers=auth_headers(seed_academic_context["faculty_user"]),
        json={"code": "IT", "name": "Information Technology"},
    )
    assert fac_res.status_code == 403

    # Deleting department with faculty/students is blocked
    del_res = client.delete(
        f"/api/v1/departments/{dept_id}",
        headers=auth_headers(hod_user),
    )
    assert del_res.status_code == 409
    assert "faculty member(s)" in del_res.json()["error"]["message"]
