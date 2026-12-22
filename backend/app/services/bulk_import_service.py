import csv
import io
import re
from typing import Any

from email_validator import EmailNotValidError, validate_email
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BadRequestError
from app.core.security import hash_password
from app.models.academic_year import AcademicYear
from app.models.department import Department
from app.models.section import Section
from app.models.staff import EmploymentStatus, Staff, StaffQualification
from app.models.student import Student
from app.models.user import User, UserRole
from app.repositories.audit_log_repo import AuditLogRepository
from app.schemas.bulk_import import (
    BulkImportResponse,
    BulkImportRowError,
    ImportFieldDef,
    ImportPreviewResponse,
    ImportPreviewRow,
    ImportType,
    ImportValidateResponse,
    ValidatedRowResult,
)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_IMPORT_ROWS = 5000

FACULTY_FIELDS: list[ImportFieldDef] = [
    ImportFieldDef(
        key="staff_id",
        label="Staff ID",
        required=True,
        description="Unique employee/staff identifier (2-40 chars)",
        example="FAC101",
    ),
    ImportFieldDef(
        key="full_name",
        label="Full Name",
        required=True,
        description="Faculty member's full name (2-150 chars)",
        example="Dr. Kavitha Raman",
    ),
    ImportFieldDef(
        key="email",
        label="Email",
        required=True,
        description="Unique institutional email address",
        example="kavitha.r@college.edu",
    ),
    ImportFieldDef(
        key="phone",
        label="Phone",
        required=True,
        description="Contact phone number (6-30 chars)",
        example="+91-9876543210",
    ),
    ImportFieldDef(
        key="department",
        label="Department",
        required=True,
        description="Active department code or name (e.g. CSE)",
        example="CSE",
    ),
    ImportFieldDef(
        key="designation",
        label="Designation",
        required=True,
        description="Academic designation (2-100 chars)",
        example="Assistant Professor",
    ),
    ImportFieldDef(
        key="employment_status",
        label="Employment Status",
        required=True,
        description="PERMANENT, CONTRACT, VISITING, or ON_PROBATION",
        example="PERMANENT",
    ),
    ImportFieldDef(
        key="max_weekly_workload",
        label="Max Weekly Workload",
        required=False,
        description="Maximum weekly teaching hours (1-45, defaults to 18)",
        example="18",
    ),
    ImportFieldDef(
        key="qualification",
        label="Qualification",
        required=False,
        description="Primary degree/qualification (e.g. Ph.D., M.E.)",
        example="Ph.D.",
    ),
    ImportFieldDef(
        key="specialization",
        label="Specialization",
        required=False,
        description="Primary specialization area",
        example="Artificial Intelligence",
    ),
    ImportFieldDef(
        key="password",
        label="Password",
        required=False,
        description="Initial password (min 8 chars; optional if Default Password is set)",
        example="Faculty@123",
    ),
]

STUDENT_FIELDS: list[ImportFieldDef] = [
    ImportFieldDef(
        key="register_number",
        label="Register Number",
        required=True,
        description="Unique student register number (3-40 chars)",
        example="26CSE001",
    ),
    ImportFieldDef(
        key="full_name",
        label="Student Name",
        required=True,
        description="Student full name (2-150 chars)",
        example="Ananya Krishnan",
    ),
    ImportFieldDef(
        key="email",
        label="Email",
        required=True,
        description="Unique institutional email address",
        example="ananya.k@college.edu",
    ),
    ImportFieldDef(
        key="phone",
        label="Phone",
        required=True,
        description="Contact phone number (6-30 chars)",
        example="+91-9876500101",
    ),
    ImportFieldDef(
        key="department",
        label="Department",
        required=True,
        description="Active department code or name (e.g. CSE)",
        example="CSE",
    ),
    ImportFieldDef(
        key="academic_year",
        label="Academic Year",
        required=True,
        description="Configured academic year name (e.g. 2026-2027)",
        example="2026-2027",
    ),
    ImportFieldDef(
        key="semester_number",
        label="Semester",
        required=True,
        description="Semester number (1-12) configured under the academic year",
        example="1",
    ),
    ImportFieldDef(
        key="current_year",
        label="Year of Study",
        required=True,
        description="Current year of study (1-6)",
        example="1",
    ),
    ImportFieldDef(
        key="section",
        label="Section",
        required=True,
        description="Section name (1-10 chars, e.g. A)",
        example="A",
    ),
    ImportFieldDef(
        key="admission_year",
        label="Admission Year",
        required=False,
        description="Admission year (2000-2100; auto-calculated if omitted)",
        example="2026",
    ),
    ImportFieldDef(
        key="password",
        label="Password",
        required=False,
        description="Initial password (min 8 chars; optional if Default Password is set)",
        example="Student@123",
    ),
]

FACULTY_ALIASES: dict[str, set[str]] = {
    "staff_id": {"staffid", "employeeid", "empid", "facultyid", "id", "staffcode"},
    "full_name": {"fullname", "name", "facultyname", "staffname"},
    "email": {"email", "emailid", "mail", "mailid", "institutionalemail"},
    "phone": {"phone", "phonenumber", "mobile", "mobilenumber", "contact", "contactnumber"},
    "department": {"department", "departmentcode", "dept", "deptcode", "departmentname"},
    "designation": {"designation", "role", "title", "position"},
    "employment_status": {"employmentstatus", "status", "employmenttype", "type"},
    "max_weekly_workload": {"maxweeklyworkload", "workload", "weeklyworkload", "maxhours"},
    "qualification": {"qualification", "degree", "highestqualification"},
    "specialization": {"specialization", "specialisation", "branch"},
    "password": {"password", "initialpassword"},
}

STUDENT_ALIASES: dict[str, set[str]] = {
    "register_number": {"registernumber", "regno", "rollnumber", "rollno", "studentid"},
    "full_name": {"fullname", "name", "studentname"},
    "email": {"email", "emailid", "mail", "mailid", "institutionalemail"},
    "phone": {"phone", "phonenumber", "mobile", "mobilenumber", "contact", "contactnumber"},
    "department": {"department", "departmentcode", "dept", "deptcode", "departmentname"},
    "academic_year": {"academicyear", "ay", "session", "academicsession"},
    "semester_number": {"semesternumber", "semester", "sem", "semesterno"},
    "current_year": {"currentyear", "year", "yearofstudy", "studyyear"},
    "section": {"section", "sectionname", "sec"},
    "admission_year": {"admissionyear", "batchyear", "joiningyear"},
    "password": {"password", "initialpassword"},
}


def _norm_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.strip().lower())


def _cell_to_str(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return str(value).strip()
    return str(value).strip()


def _parse_int_like(value: str) -> int | None:
    cleaned = value.strip()
    if not cleaned:
        return None
    if re.fullmatch(r"-?\d+", cleaned):
        return int(cleaned)
    match = re.search(r"\b(\d+)\b", cleaned)
    if match:
        return int(match.group(1))
    return None


def _normalize_employment_status(raw: str) -> EmploymentStatus | None:
    cleaned = re.sub(r"[\s-]+", "_", raw.strip().upper())
    aliases = {
        "FULL_TIME": EmploymentStatus.PERMANENT,
        "REGULAR": EmploymentStatus.PERMANENT,
        "PROBATION": EmploymentStatus.ON_PROBATION,
    }
    if cleaned in aliases:
        return aliases[cleaned]
    try:
        return EmploymentStatus(cleaned)
    except ValueError:
        return None


class BulkImportService:
    def __init__(self) -> None:
        self.audit_repo = AuditLogRepository()

    def get_fields(self, import_type: ImportType) -> list[ImportFieldDef]:
        return FACULTY_FIELDS if import_type == "faculty" else STUDENT_FIELDS

    def parse_uploaded_file(
        self,
        *,
        filename: str,
        raw_bytes: bytes,
        import_type: ImportType,
    ) -> ImportPreviewResponse:
        if not filename:
            raise BadRequestError("Uploaded file name is missing.")
        lower_name = filename.lower()
        if not (lower_name.endswith(".xlsx") or lower_name.endswith(".csv")):
            raise BadRequestError("Only .xlsx and .csv files are supported.")
        if len(raw_bytes) == 0:
            raise BadRequestError("Uploaded file is empty.")
        if len(raw_bytes) > MAX_UPLOAD_BYTES:
            raise BadRequestError("File size exceeds the 5 MB limit.")

        if lower_name.endswith(".xlsx"):
            headers, raw_rows = self._parse_xlsx(raw_bytes)
        else:
            headers, raw_rows = self._parse_csv(raw_bytes)

        if not headers:
            raise BadRequestError("The uploaded file does not contain a header row.")
        if not raw_rows:
            raise BadRequestError("The uploaded file contains no data rows.")
        if len(raw_rows) > MAX_IMPORT_ROWS:
            raise BadRequestError(f"Maximum {MAX_IMPORT_ROWS} rows per upload.")

        suggested_mapping, unmapped_headers = self._suggest_mapping(headers, import_type)
        preview_rows = [
            ImportPreviewRow(row_number=idx, values=row_dict)
            for idx, row_dict in raw_rows
        ]
        return ImportPreviewResponse(
            import_type=import_type,
            file_name=filename,
            headers=headers,
            suggested_mapping=suggested_mapping,
            unmapped_headers=unmapped_headers,
            available_fields=self.get_fields(import_type),
            rows=preview_rows,
            total_rows=len(preview_rows),
        )

    def _parse_xlsx(self, raw_bytes: bytes) -> tuple[list[str], list[tuple[int, dict[str, str]]]]:
        wb = None
        try:
            wb = load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
            ws = wb.active
            if ws is None:
                raise BadRequestError("Workbook has no active worksheet.")
            rows_iter = ws.iter_rows(values_only=True)
            header_tuple = next(rows_iter, None)
            if not header_tuple:
                return [], []
            headers: list[str] = []
            seen_headers: dict[str, int] = {}
            for idx, cell in enumerate(header_tuple):
                name = _cell_to_str(cell) or f"Column_{idx + 1}"
                if name in seen_headers:
                    seen_headers[name] += 1
                    name = f"{name}_{seen_headers[name]}"
                else:
                    seen_headers[name] = 1
                headers.append(name)

            parsed_rows: list[tuple[int, dict[str, str]]] = []
            for row_num, values in enumerate(rows_iter, start=2):
                row_dict = {
                    headers[i]: _cell_to_str(values[i] if i < len(values) else None)
                    for i in range(len(headers))
                }
                if any(v != "" for v in row_dict.values()):
                    parsed_rows.append((row_num, row_dict))
            return headers, parsed_rows
        except BadRequestError:
            raise
        except Exception as exc:
            raise BadRequestError(f"Unable to read Excel workbook: {exc}") from exc
        finally:
            if wb is not None:
                wb.close()

    def _parse_csv(self, raw_bytes: bytes) -> tuple[list[str], list[tuple[int, dict[str, str]]]]:
        try:
            text_content = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            text_content = raw_bytes.decode("latin-1")

        reader = csv.reader(io.StringIO(text_content))
        header_row = next(reader, None)
        if not header_row:
            return [], []

        headers: list[str] = []
        seen_headers: dict[str, int] = {}
        for idx, cell in enumerate(header_row):
            name = cell.strip() or f"Column_{idx + 1}"
            if name in seen_headers:
                seen_headers[name] += 1
                name = f"{name}_{seen_headers[name]}"
            else:
                seen_headers[name] = 1
            headers.append(name)

        parsed_rows: list[tuple[int, dict[str, str]]] = []
        for row_num, values in enumerate(reader, start=2):
            row_dict = {
                headers[i]: (values[i].strip() if i < len(values) else "")
                for i in range(len(headers))
            }
            if any(v != "" for v in row_dict.values()):
                parsed_rows.append((row_num, row_dict))
        return headers, parsed_rows

    def _suggest_mapping(
        self, headers: list[str], import_type: ImportType
    ) -> tuple[dict[str, str], list[str]]:
        aliases = FACULTY_ALIASES if import_type == "faculty" else STUDENT_ALIASES
        mapping: dict[str, str] = {}
        unmapped: list[str] = []
        used_targets: set[str] = set()

        for header in headers:
            norm = _norm_header(header)
            matched_field: str | None = None
            for field_key, field_aliases in aliases.items():
                if field_key in used_targets:
                    continue
                if norm == _norm_header(field_key) or norm in field_aliases:
                    matched_field = field_key
                    break
            if matched_field is not None:
                mapping[header] = matched_field
                used_targets.add(matched_field)
            else:
                unmapped.append(header)
        return mapping, unmapped

    def _apply_mapping(
        self,
        raw_values: dict[str, str],
        mapping: dict[str, str],
        import_type: ImportType,
    ) -> dict[str, str]:
        valid_keys = {f.key for f in self.get_fields(import_type)}
        if not mapping:
            return {k: v.strip() for k, v in raw_values.items() if k in valid_keys}
        mapped: dict[str, str] = {}
        for source_col, target_field in mapping.items():
            if target_field and target_field in valid_keys:
                mapped[target_field] = raw_values.get(source_col, "").strip()
        return mapped

    def validate_rows(
        self,
        db: Session,
        *,
        import_type: ImportType,
        mapping: dict[str, str],
        rows: list[ImportPreviewRow],
        default_password: str | None = None,
    ) -> ImportValidateResponse:
        if not rows:
            raise BadRequestError("No rows provided for validation.")

        fields = self.get_fields(import_type)
        required_keys = [f.key for f in fields if f.required]
        mapped_targets = set(mapping.values()) if mapping else set(rows[0].values.keys())
        missing_required = [k for k in required_keys if k not in mapped_targets]

        if import_type == "faculty":
            results, _ = self._validate_faculty_rows(
                db, mapping=mapping, rows=rows, default_password=default_password
            )
        else:
            results, _ = self._validate_student_rows(
                db, mapping=mapping, rows=rows, default_password=default_password
            )

        valid_count = sum(1 for r in results if r.status == "valid")
        invalid_count = sum(1 for r in results if r.status == "invalid")
        duplicate_count = sum(1 for r in results if r.status == "duplicate")

        return ImportValidateResponse(
            import_type=import_type,
            total_rows=len(results),
            valid_count=valid_count,
            invalid_count=invalid_count,
            duplicate_count=duplicate_count,
            missing_required_fields=missing_required,
            rows=results,
        )

    def _validate_faculty_rows(
        self,
        db: Session,
        *,
        mapping: dict[str, str],
        rows: list[ImportPreviewRow],
        default_password: str | None,
    ) -> tuple[list[ValidatedRowResult], list[tuple[int, dict[str, Any]]]]:
        departments = db.scalars(select(Department)).all()
        dept_by_code = {d.code.strip().upper(): d for d in departments}
        dept_by_name = {d.name.strip().lower(): d for d in departments}

        existing_staff_ids = {
            sid.strip().upper()
            for sid in db.scalars(select(Staff.staff_id)).all()
        }
        existing_emails = {
            e.strip().lower()
            for e in db.scalars(select(User.email)).all()
        } | {
            e.strip().lower()
            for e in db.scalars(select(Staff.email)).all()
        }

        seen_staff_ids: set[str] = set()
        seen_emails: set[str] = set()
        results: list[ValidatedRowResult] = []
        valid_payloads: list[tuple[int, dict[str, Any]]] = []

        for row in rows:
            vals = self._apply_mapping(row.values, mapping, "faculty")
            cell_errors: dict[str, str] = {}
            is_duplicate = False

            staff_id = vals.get("staff_id", "").strip().upper()
            full_name = vals.get("full_name", "").strip()
            email_raw = vals.get("email", "").strip()
            phone = vals.get("phone", "").strip()
            dept_raw = vals.get("department", "").strip()
            designation = vals.get("designation", "").strip()
            status_raw = vals.get("employment_status", "").strip()
            workload_raw = vals.get("max_weekly_workload", "").strip()
            qualification = vals.get("qualification", "").strip()
            specialization = vals.get("specialization", "").strip()
            password = vals.get("password", "").strip() or (default_password or "").strip()

            if len(staff_id) < 2 or len(staff_id) > 40:
                cell_errors["staff_id"] = "Staff ID must be 2-40 characters."
            elif staff_id in seen_staff_ids:
                cell_errors["staff_id"] = f"Duplicate Staff ID '{staff_id}' in file."
                is_duplicate = True
            elif staff_id in existing_staff_ids:
                cell_errors["staff_id"] = f"Staff ID '{staff_id}' already exists in database."
                is_duplicate = True

            if len(full_name) < 2 or len(full_name) > 150:
                cell_errors["full_name"] = "Full name must be 2-150 characters."

            normalized_email = ""
            if not email_raw:
                cell_errors["email"] = "Email is required."
            else:
                try:
                    normalized_email = validate_email(
                        email_raw, check_deliverability=False
                    ).normalized.lower()
                    if normalized_email in seen_emails:
                        cell_errors["email"] = f"Duplicate email '{normalized_email}' in file."
                        is_duplicate = True
                    elif normalized_email in existing_emails:
                        cell_errors["email"] = f"Email '{normalized_email}' already exists in database."
                        is_duplicate = True
                except EmailNotValidError:
                    cell_errors["email"] = f"Invalid email format '{email_raw}'."

            if len(phone) < 6 or len(phone) > 30:
                cell_errors["phone"] = "Phone must be 6-30 characters."

            dept = dept_by_code.get(dept_raw.upper()) or dept_by_name.get(dept_raw.lower())
            if dept is None:
                cell_errors["department"] = f"Department '{dept_raw}' not found."
            elif not dept.is_active:
                cell_errors["department"] = f"Department '{dept.code}' is inactive."

            if len(designation) < 2 or len(designation) > 100:
                cell_errors["designation"] = "Designation must be 2-100 characters."

            emp_status = _normalize_employment_status(status_raw) if status_raw else None
            if emp_status is None:
                cell_errors["employment_status"] = (
                    "Must be PERMANENT, CONTRACT, VISITING, or ON_PROBATION."
                )

            workload = 18
            if workload_raw:
                parsed_w = _parse_int_like(workload_raw)
                if parsed_w is None or not (1 <= parsed_w <= 45):
                    cell_errors["max_weekly_workload"] = "Workload must be an integer between 1 and 45."
                else:
                    workload = parsed_w

            if len(password) < 8:
                cell_errors["password"] = (
                    "Password must be at least 8 characters (via column or Default Password)."
                )

            if cell_errors:
                status_label = "duplicate" if is_duplicate and len(cell_errors) <= 2 else "invalid"
                if is_duplicate and all(
                    k in ("staff_id", "email") for k in cell_errors
                ):
                    status_label = "duplicate"
                results.append(
                    ValidatedRowResult(
                        row_number=row.row_number,
                        status=status_label,
                        mapped_values=vals,
                        cell_errors=cell_errors,
                        errors=list(cell_errors.values()),
                    )
                )
            else:
                seen_staff_ids.add(staff_id)
                seen_emails.add(normalized_email)
                results.append(
                    ValidatedRowResult(
                        row_number=row.row_number,
                        status="valid",
                        mapped_values=vals,
                    )
                )
                valid_payloads.append(
                    (
                        row.row_number,
                        {
                            "staff_id": staff_id,
                            "full_name": full_name,
                            "email": normalized_email,
                            "phone": phone,
                            "department_id": dept.id,  # type: ignore[union-attr]
                            "designation": designation,
                            "employment_status": emp_status,
                            "max_weekly_workload": workload,
                            "qualification": qualification,
                            "specialization": specialization,
                            "password": password,
                        },
                    )
                )

        return results, valid_payloads

    def _validate_student_rows(
        self,
        db: Session,
        *,
        mapping: dict[str, str],
        rows: list[ImportPreviewRow],
        default_password: str | None,
    ) -> tuple[list[ValidatedRowResult], list[tuple[int, dict[str, Any]]]]:
        departments = db.scalars(select(Department)).all()
        dept_by_code = {d.code.strip().upper(): d for d in departments}
        dept_by_name = {d.name.strip().lower(): d for d in departments}

        academic_years = db.scalars(
            select(AcademicYear).options(selectinload(AcademicYear.semesters))
        ).all()
        ay_by_name = {ay.name.strip(): ay for ay in academic_years}

        sections = db.scalars(select(Section)).all()
        sections_by_context: dict[tuple[Any, Any, Any, int], dict[str, Section]] = {}
        for sec in sections:
            ctx = (sec.department_id, sec.academic_year_id, sec.semester_id, sec.year_of_study)
            sections_by_context.setdefault(ctx, {})[sec.name.strip().upper()] = sec

        existing_regs = {
            r.strip().upper()
            for r in db.scalars(select(Student.register_number)).all()
        }
        existing_emails = {
            e.strip().lower()
            for e in db.scalars(select(User.email)).all()
        } | {
            e.strip().lower()
            for e in db.scalars(select(Student.email)).all()
        }

        seen_regs: set[str] = set()
        seen_emails: set[str] = set()
        results: list[ValidatedRowResult] = []
        valid_payloads: list[tuple[int, dict[str, Any]]] = []

        for row in rows:
            vals = self._apply_mapping(row.values, mapping, "students")
            cell_errors: dict[str, str] = {}
            is_duplicate = False

            reg_no = vals.get("register_number", "").strip().upper()
            full_name = vals.get("full_name", "").strip()
            email_raw = vals.get("email", "").strip()
            phone = vals.get("phone", "").strip()
            dept_raw = vals.get("department", "").strip()
            ay_raw = vals.get("academic_year", "").strip()
            sem_raw = vals.get("semester_number", "").strip()
            curr_year_raw = vals.get("current_year", "").strip()
            section_raw = vals.get("section", "").strip().upper()
            adm_year_raw = vals.get("admission_year", "").strip()
            password = vals.get("password", "").strip() or (default_password or "").strip()

            if len(reg_no) < 3 or len(reg_no) > 40:
                cell_errors["register_number"] = "Register number must be 3-40 characters."
            elif reg_no in seen_regs:
                cell_errors["register_number"] = f"Duplicate register number '{reg_no}' in file."
                is_duplicate = True
            elif reg_no in existing_regs:
                cell_errors["register_number"] = (
                    f"Register number '{reg_no}' already exists in database."
                )
                is_duplicate = True

            if len(full_name) < 2 or len(full_name) > 150:
                cell_errors["full_name"] = "Student name must be 2-150 characters."

            normalized_email = ""
            if not email_raw:
                cell_errors["email"] = "Email is required."
            else:
                try:
                    normalized_email = validate_email(
                        email_raw, check_deliverability=False
                    ).normalized.lower()
                    if normalized_email in seen_emails:
                        cell_errors["email"] = f"Duplicate email '{normalized_email}' in file."
                        is_duplicate = True
                    elif normalized_email in existing_emails:
                        cell_errors["email"] = (
                            f"Email '{normalized_email}' already exists in database."
                        )
                        is_duplicate = True
                except EmailNotValidError:
                    cell_errors["email"] = f"Invalid email format '{email_raw}'."

            if len(phone) < 6 or len(phone) > 30:
                cell_errors["phone"] = "Phone must be 6-30 characters."

            dept = dept_by_code.get(dept_raw.upper()) or dept_by_name.get(dept_raw.lower())
            if dept is None:
                cell_errors["department"] = f"Department '{dept_raw}' not found."
            elif not dept.is_active:
                cell_errors["department"] = f"Department '{dept.code}' is inactive."

            ay = ay_by_name.get(ay_raw)
            if ay is None:
                cell_errors["academic_year"] = f"Academic year '{ay_raw}' not found."

            sem_num = _parse_int_like(sem_raw)
            semester = None
            if sem_num is None or not (1 <= sem_num <= 12):
                cell_errors["semester_number"] = "Semester must be a number between 1 and 12."
            elif ay is not None:
                semester = next((s for s in ay.semesters if s.number == sem_num), None)
                if semester is None:
                    cell_errors["semester_number"] = (
                        f"Semester {sem_num} does not exist in academic year '{ay.name}'."
                    )

            curr_year = _parse_int_like(curr_year_raw)
            if curr_year is None or not (1 <= curr_year <= 6):
                cell_errors["current_year"] = "Current year must be between 1 and 6."

            if not section_raw or len(section_raw) > 10:
                cell_errors["section"] = "Section must be 1-10 characters."
            elif (
                dept is not None
                and ay is not None
                and semester is not None
                and curr_year is not None
            ):
                ctx_sections = sections_by_context.get(
                    (dept.id, ay.id, semester.id, curr_year)
                )
                if ctx_sections:
                    matched_sec = ctx_sections.get(section_raw)
                    if matched_sec is None:
                        cell_errors["section"] = (
                            f"Section '{section_raw}' is not configured for {dept.code} Year {curr_year}."
                        )
                    elif not matched_sec.is_active:
                        cell_errors["section"] = f"Section '{section_raw}' is inactive."

            adm_year: int | None = None
            if adm_year_raw:
                adm_year = _parse_int_like(adm_year_raw)
                if adm_year is None or not (2000 <= adm_year <= 2100):
                    cell_errors["admission_year"] = "Admission year must be between 2000 and 2100."
            elif ay is not None and curr_year is not None:
                ay_start = ay.start_date.year
                adm_year = ay_start - (curr_year - 1)

            if adm_year is None and "admission_year" not in cell_errors:
                cell_errors["admission_year"] = "Admission year could not be determined."

            if len(password) < 8:
                cell_errors["password"] = (
                    "Password must be at least 8 characters (via column or Default Password)."
                )

            if cell_errors:
                status_label = (
                    "duplicate"
                    if is_duplicate and all(k in ("register_number", "email") for k in cell_errors)
                    else "invalid"
                )
                results.append(
                    ValidatedRowResult(
                        row_number=row.row_number,
                        status=status_label,
                        mapped_values=vals,
                        cell_errors=cell_errors,
                        errors=list(cell_errors.values()),
                    )
                )
            else:
                seen_regs.add(reg_no)
                seen_emails.add(normalized_email)
                results.append(
                    ValidatedRowResult(
                        row_number=row.row_number,
                        status="valid",
                        mapped_values=vals,
                    )
                )
                valid_payloads.append(
                    (
                        row.row_number,
                        {
                            "register_number": reg_no,
                            "full_name": full_name,
                            "email": normalized_email,
                            "phone": phone,
                            "department_id": dept.id,  # type: ignore[union-attr]
                            "academic_year_id": ay.id,  # type: ignore[union-attr]
                            "semester_id": semester.id,  # type: ignore[union-attr]
                            "current_year": curr_year,
                            "section": section_raw,
                            "admission_year": adm_year,
                            "password": password,
                        },
                    )
                )

        return results, valid_payloads

    def import_faculty(
        self,
        db: Session,
        *,
        mapping: dict[str, str],
        rows: list[ImportPreviewRow],
        default_password: str | None,
        skip_invalid: bool,
        actor: User,
    ) -> BulkImportResponse:
        if not rows:
            raise BadRequestError("No rows provided for import.")

        validation_results, valid_payloads = self._validate_faculty_rows(
            db, mapping=mapping, rows=rows, default_password=default_password
        )
        errors = [
            BulkImportRowError(
                row_number=r.row_number,
                identifier=r.mapped_values.get("staff_id") or None,
                email=r.mapped_values.get("email") or None,
                status="duplicate" if r.status == "duplicate" else "invalid",
                reason="; ".join(r.errors),
            )
            for r in validation_results
            if r.status != "valid"
        ]
        duplicate_count = sum(1 for e in errors if e.status == "duplicate")

        if errors and not skip_invalid:
            return BulkImportResponse(
                import_type="faculty",
                total_rows=len(rows),
                imported_count=0,
                skipped_count=len(rows),
                failed_count=len(errors),
                duplicate_count=duplicate_count,
                errors=errors,
                imported_ids=[],
            )

        imported_ids: list[str] = []
        for row_num, item in valid_payloads:
            try:
                with db.begin_nested():
                    user = User(
                        email=item["email"],
                        full_name=item["full_name"],
                        password_hash=hash_password(item["password"]),
                        role=UserRole.FACULTY,
                        is_active=True,
                    )
                    db.add(user)
                    db.flush()

                    staff = Staff(
                        user_id=user.id,
                        department_id=item["department_id"],
                        staff_id=item["staff_id"],
                        full_name=item["full_name"],
                        email=item["email"],
                        phone=item["phone"],
                        designation=item["designation"],
                        employment_status=item["employment_status"],
                        max_weekly_workload=item["max_weekly_workload"],
                        is_active=True,
                    )
                    db.add(staff)
                    db.flush()

                    if item["qualification"]:
                        db.add(
                            StaffQualification(
                                staff_id=staff.id,
                                qualification=item["qualification"],
                                specialization=item["specialization"] or "General",
                                is_primary=True,
                            )
                        )
                        db.flush()

                    imported_ids.append(str(staff.id))
            except IntegrityError:
                duplicate_count += 1
                errors.append(
                    BulkImportRowError(
                        row_number=row_num,
                        identifier=item["staff_id"],
                        email=item["email"],
                        status="duplicate",
                        reason="Concurrent duplicate Staff ID or email detected during insert.",
                    )
                )

        if imported_ids:
            self.audit_repo.create(
                db,
                actor_user_id=actor.id,
                action="FACULTY_BULK_IMPORTED",
                entity_type="staff",
                entity_id=None,
                summary=f"Bulk imported {len(imported_ids)} faculty member(s) from Excel/CSV",
                details={
                    "imported_count": len(imported_ids),
                    "failed_count": len(errors),
                    "duplicate_count": duplicate_count,
                },
            )
            db.commit()
        else:
            db.rollback()

        return BulkImportResponse(
            import_type="faculty",
            total_rows=len(rows),
            imported_count=len(imported_ids),
            skipped_count=len(errors),
            failed_count=len(errors),
            duplicate_count=duplicate_count,
            errors=errors,
            imported_ids=imported_ids,
        )

    def import_students(
        self,
        db: Session,
        *,
        mapping: dict[str, str],
        rows: list[ImportPreviewRow],
        default_password: str | None,
        skip_invalid: bool,
        actor: User,
    ) -> BulkImportResponse:
        if not rows:
            raise BadRequestError("No rows provided for import.")

        validation_results, valid_payloads = self._validate_student_rows(
            db, mapping=mapping, rows=rows, default_password=default_password
        )
        errors = [
            BulkImportRowError(
                row_number=r.row_number,
                identifier=r.mapped_values.get("register_number") or None,
                email=r.mapped_values.get("email") or None,
                status="duplicate" if r.status == "duplicate" else "invalid",
                reason="; ".join(r.errors),
            )
            for r in validation_results
            if r.status != "valid"
        ]
        duplicate_count = sum(1 for e in errors if e.status == "duplicate")

        if errors and not skip_invalid:
            return BulkImportResponse(
                import_type="students",
                total_rows=len(rows),
                imported_count=0,
                skipped_count=len(rows),
                failed_count=len(errors),
                duplicate_count=duplicate_count,
                errors=errors,
                imported_ids=[],
            )

        imported_ids: list[str] = []
        for row_num, item in valid_payloads:
            try:
                with db.begin_nested():
                    user = User(
                        email=item["email"],
                        full_name=item["full_name"],
                        password_hash=hash_password(item["password"]),
                        role=UserRole.STUDENT,
                        is_active=True,
                    )
                    db.add(user)
                    db.flush()

                    student = Student(
                        user_id=user.id,
                        department_id=item["department_id"],
                        academic_year_id=item["academic_year_id"],
                        semester_id=item["semester_id"],
                        register_number=item["register_number"],
                        full_name=item["full_name"],
                        email=item["email"],
                        phone=item["phone"],
                        current_year=item["current_year"],
                        section=item["section"],
                        admission_year=item["admission_year"],
                        graduation_year=item["admission_year"] + 4,
                        batch_academic_year=f"{item['admission_year']}-{item['admission_year'] + 4}",
                        is_active=True,
                    )
                    db.add(student)
                    db.flush()
                    imported_ids.append(str(student.id))
            except IntegrityError:
                duplicate_count += 1
                errors.append(
                    BulkImportRowError(
                        row_number=row_num,
                        identifier=item["register_number"],
                        email=item["email"],
                        status="duplicate",
                        reason="Concurrent duplicate register number or email detected during insert.",
                    )
                )

        if imported_ids:
            self.audit_repo.create(
                db,
                actor_user_id=actor.id,
                action="STUDENT_BULK_IMPORTED",
                entity_type="student",
                entity_id=None,
                summary=f"Bulk imported {len(imported_ids)} student(s) from Excel/CSV",
                details={
                    "imported_count": len(imported_ids),
                    "failed_count": len(errors),
                    "duplicate_count": duplicate_count,
                },
            )
            db.commit()
        else:
            db.rollback()

        return BulkImportResponse(
            import_type="students",
            total_rows=len(rows),
            imported_count=len(imported_ids),
            skipped_count=len(errors),
            failed_count=len(errors),
            duplicate_count=duplicate_count,
            errors=errors,
            imported_ids=imported_ids,
        )

    def build_template_xlsx(self, import_type: ImportType) -> bytes:
        fields = self.get_fields(import_type)
        wb = Workbook()
        ws = wb.active
        ws.title = "Data"

        header_fill = PatternFill(start_color="142B4A", end_color="142B4A", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        headers = [f.key for f in fields]
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            ws.column_dimensions[cell.column_letter].width = 22

        ws.append([f.example for f in fields])

        inst = wb.create_sheet("Instructions")
        inst.append(["Column Name", "Label", "Required", "Description", "Example"])
        for col_idx in range(1, 6):
            cell = inst.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            inst.column_dimensions[cell.column_letter].width = 28
        for f in fields:
            inst.append([f.key, f.label, "Yes" if f.required else "No", f.description, f.example])

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    def build_error_report(
        self,
        *,
        import_type: ImportType,
        fmt: str,
        errors: list[BulkImportRowError],
    ) -> tuple[bytes, str, str]:
        id_header = "Staff ID" if import_type == "faculty" else "Register Number"
        headers = ["Row Number", id_header, "Email", "Status", "Error Reason"]

        if fmt == "csv":
            sio = io.StringIO()
            writer = csv.writer(sio)
            writer.writerow(headers)
            for err in errors:
                writer.writerow(
                    [err.row_number, err.identifier or "", err.email or "", err.status, err.reason]
                )
            return (
                sio.getvalue().encode("utf-8-sig"),
                "text/csv; charset=utf-8",
                f"staffflow_{import_type}_import_errors.csv",
            )

        wb = Workbook()
        ws = wb.active
        ws.title = "Import Errors"
        header_fill = PatternFill(start_color="991B1B", end_color="991B1B", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            ws.column_dimensions[cell.column_letter].width = 28

        for err in errors:
            ws.append(
                [err.row_number, err.identifier or "", err.email or "", err.status, err.reason]
            )

        buf = io.BytesIO()
        wb.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"staffflow_{import_type}_import_errors.xlsx",
        )
