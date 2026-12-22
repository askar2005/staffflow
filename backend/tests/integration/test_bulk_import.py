import io
from openpyxl import Workbook
from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def _make_xlsx(headers: list[str], rows: list[list[object]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(headers)
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_template_downloads_and_unauthorized_access(
    client: TestClient, hod_user, seed_academic_context
) -> None:
    # Unauthenticated
    assert client.get("/api/v1/admin/bulk-import/template/faculty").status_code == 401

    # Faculty & Student forbidden
    fac_hdrs = auth_headers(seed_academic_context["faculty_user"])
    stu_hdrs = auth_headers(seed_academic_context["student_user"])
    assert (
        client.get("/api/v1/admin/bulk-import/template/faculty", headers=fac_hdrs).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/admin/faculty/bulk-import",
            headers=stu_hdrs,
            json={"mapping": {}, "rows": [], "skip_invalid": True},
        ).status_code
        == 403
    )

    # HOD can download both .xlsx templates
    hod_hdrs = auth_headers(hod_user)
    fac_tpl = client.get("/api/v1/admin/bulk-import/template/faculty", headers=hod_hdrs)
    assert fac_tpl.status_code == 200
    assert "spreadsheetml" in fac_tpl.headers["content-type"]

    stu_tpl = client.get("/api/v1/admin/bulk-import/template/students", headers=hod_hdrs)
    assert stu_tpl.status_code == 200
    assert "spreadsheetml" in stu_tpl.headers["content-type"]


def test_valid_faculty_excel_import_and_list_refresh(
    client: TestClient, hod_user, seed_academic_context
) -> None:
    hod_hdrs = auth_headers(hod_user)
    xlsx_bytes = _make_xlsx(
        [
            "staff_id",
            "full_name",
            "email",
            "phone",
            "department",
            "designation",
            "employment_status",
            "max_weekly_workload",
            "qualification",
            "specialization",
            "password",
        ],
        [
            [
                "FAC201",
                "Dr. Kavitha Raman",
                "kavitha.r@staffflow.edu",
                "+91-9876543211",
                "CSE",
                "Associate Professor",
                "PERMANENT",
                16,
                "Ph.D.",
                "Machine Learning",
                "FacultyPass@123",
            ],
            [
                "FAC202",
                "Prof. Vikram Joshi",
                "vikram.j@staffflow.edu",
                "+91-9876543212",
                "CSE",
                "Assistant Professor",
                "CONTRACT",
                18,
                "M.E.",
                "Networks",
                "FacultyPass@123",
            ],
        ],
    )

    preview = client.post(
        "/api/v1/admin/bulk-import/preview",
        headers=hod_hdrs,
        data={"import_type": "faculty"},
        files={"file": ("faculty.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert preview.status_code == 200, preview.text
    pdata = preview.json()
    assert pdata["total_rows"] == 2
    assert pdata["suggested_mapping"]["staff_id"] == "staff_id"

    val_resp = client.post(
        "/api/v1/admin/bulk-import/validate",
        headers=hod_hdrs,
        json={
            "import_type": "faculty",
            "mapping": pdata["suggested_mapping"],
            "rows": pdata["rows"],
        },
    )
    assert val_resp.status_code == 200
    assert val_resp.json()["valid_count"] == 2

    imp_resp = client.post(
        "/api/v1/admin/faculty/bulk-import",
        headers=hod_hdrs,
        json={
            "mapping": pdata["suggested_mapping"],
            "rows": pdata["rows"],
            "skip_invalid": True,
        },
    )
    assert imp_resp.status_code == 200, imp_resp.text
    idata = imp_resp.json()
    assert idata["imported_count"] == 2
    assert idata["failed_count"] == 0

    listed = client.get("/api/v1/faculty?page=1&page_size=20", headers=hod_hdrs)
    assert listed.status_code == 200
    staff_ids = {item["staff_id"] for item in listed.json()["items"]}
    assert {"FAC201", "FAC202"}.issubset(staff_ids)


def test_valid_student_excel_import_and_list_refresh(
    client: TestClient, hod_user, seed_academic_context
) -> None:
    hod_hdrs = auth_headers(hod_user)
    xlsx_bytes = _make_xlsx(
        [
            "register_number",
            "full_name",
            "email",
            "phone",
            "department",
            "academic_year",
            "semester_number",
            "current_year",
            "section",
            "admission_year",
        ],
        [
            [
                "25CSE101",
                "Aarav Menon",
                "aarav.m@staffflow.edu",
                "+91-9876500201",
                "CSE",
                "2026-2027",
                3,
                2,
                "A",
                2025,
            ],
            [
                "25CSE102",
                "Diya Nair",
                "diya.n@staffflow.edu",
                "+91-9876500202",
                "CSE",
                "2026-2027",
                3,
                2,
                "B",
                2025,
            ],
        ],
    )

    resp = client.post(
        "/api/v1/admin/students/bulk-import/upload",
        headers=hod_hdrs,
        data={"default_password": "StudentPass@123", "skip_invalid": "true"},
        files={"file": ("students.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["imported_count"] == 2
    assert data["failed_count"] == 0

    listed = client.get("/api/v1/students?page=1&page_size=20", headers=hod_hdrs)
    assert listed.status_code == 200
    regs = {item["register_number"] for item in listed.json()["items"]}
    assert {"25CSE101", "25CSE102"}.issubset(regs)


def test_partial_validation_failures_duplicates_and_error_report(
    client: TestClient, hod_user, seed_academic_context
) -> None:
    hod_hdrs = auth_headers(hod_user)
    existing_staff_id = seed_academic_context["staff"].staff_id

    # Faculty partial failure: 1 valid, 1 invalid email, 1 duplicate staff_id, 1 invalid department
    fac_xlsx = _make_xlsx(
        [
            "staff_id",
            "full_name",
            "email",
            "phone",
            "department",
            "designation",
            "employment_status",
            "password",
        ],
        [
            [
                "FAC301",
                "Dr. Valid User",
                "valid.fac@staffflow.edu",
                "+91-9876543299",
                "CSE",
                "Professor",
                "PERMANENT",
                "FacultyPass@123",
            ],
            [
                "FAC302",
                "Bad Email User",
                "not-an-email",
                "+91-9876543298",
                "CSE",
                "Professor",
                "PERMANENT",
                "FacultyPass@123",
            ],
            [
                existing_staff_id,
                "Dup Staff ID",
                "dup.staff@staffflow.edu",
                "+91-9876543297",
                "CSE",
                "Professor",
                "PERMANENT",
                "FacultyPass@123",
            ],
            [
                "FAC304",
                "Bad Dept User",
                "bad.dept@staffflow.edu",
                "+91-9876543296",
                "UNKNOWN_DEPT",
                "Professor",
                "PERMANENT",
                "FacultyPass@123",
            ],
        ],
    )

    fac_resp = client.post(
        "/api/v1/admin/faculty/bulk-import/upload",
        headers=hod_hdrs,
        data={"skip_invalid": "true"},
        files={"file": ("fac_partial.xlsx", fac_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert fac_resp.status_code == 200
    fdata = fac_resp.json()
    assert fdata["total_rows"] == 4
    assert fdata["imported_count"] == 1
    assert fdata["failed_count"] == 3
    assert fdata["duplicate_count"] == 1

    # Error report download (.xlsx and .csv)
    err_xlsx = client.post(
        "/api/v1/admin/bulk-import/error-report",
        headers=hod_hdrs,
        json={"import_type": "faculty", "format": "xlsx", "errors": fdata["errors"]},
    )
    assert err_xlsx.status_code == 200
    assert "spreadsheetml" in err_xlsx.headers["content-type"]

    err_csv = client.post(
        "/api/v1/admin/bulk-import/error-report",
        headers=hod_hdrs,
        json={"import_type": "faculty", "format": "csv", "errors": fdata["errors"]},
    )
    assert err_csv.status_code == 200
    assert "text/csv" in err_csv.headers["content-type"]

    # Student duplicate register number + invalid department
    existing_reg = seed_academic_context["student"].register_number
    stu_xlsx = _make_xlsx(
        [
            "register_number",
            "full_name",
            "email",
            "phone",
            "department",
            "academic_year",
            "semester_number",
            "current_year",
            "section",
        ],
        [
            [
                existing_reg,
                "Dup Student",
                "dup.stu@staffflow.edu",
                "+91-9876500301",
                "CSE",
                "2026-2027",
                3,
                2,
                "A",
            ],
            [
                "25CSE999",
                "Bad Dept Student",
                "baddept.stu@staffflow.edu",
                "+91-9876500302",
                "NOPE",
                "2026-2027",
                3,
                2,
                "A",
            ],
        ],
    )
    stu_resp = client.post(
        "/api/v1/admin/students/bulk-import/upload",
        headers=hod_hdrs,
        data={"default_password": "StudentPass@123", "skip_invalid": "true"},
        files={"file": ("stu_partial.xlsx", stu_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert stu_resp.status_code == 200
    sdata = stu_resp.json()
    assert sdata["imported_count"] == 0
    assert sdata["duplicate_count"] == 1
    assert sdata["failed_count"] == 2


def test_missing_columns_empty_and_large_file_rejections(
    client: TestClient, hod_user
) -> None:
    hod_hdrs = auth_headers(hod_user)

    # Empty file
    empty_resp = client.post(
        "/api/v1/admin/bulk-import/preview",
        headers=hod_hdrs,
        data={"import_type": "faculty"},
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert empty_resp.status_code == 400

    # Header-only file (no data rows)
    header_only = _make_xlsx(["staff_id", "full_name"], [])
    no_rows_resp = client.post(
        "/api/v1/admin/bulk-import/preview",
        headers=hod_hdrs,
        data={"import_type": "faculty"},
        files={"file": ("header_only.xlsx", header_only, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert no_rows_resp.status_code == 400

    # Oversized (> 5 MB)
    oversized = b"a,b\n" + (b"x" * (5 * 1024 * 1024 + 100))
    big_resp = client.post(
        "/api/v1/admin/bulk-import/preview",
        headers=hod_hdrs,
        data={"import_type": "faculty"},
        files={"file": ("huge.csv", oversized, "text/csv")},
    )
    assert big_resp.status_code == 400

    # Missing required columns detected in validate
    missing_cols = client.post(
        "/api/v1/admin/bulk-import/validate",
        headers=hod_hdrs,
        json={
            "import_type": "faculty",
            "mapping": {"Col1": "full_name"},
            "rows": [{"row_number": 2, "values": {"Col1": "Only Name"}}],
        },
    )
    assert missing_cols.status_code == 200
    mdata = missing_cols.json()
    assert "staff_id" in mdata["missing_required_fields"]
    assert mdata["invalid_count"] == 1
