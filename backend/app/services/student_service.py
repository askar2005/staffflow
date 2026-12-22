import csv
import io
import uuid

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.security import hash_password
from app.models.academic_year import AcademicYear, Semester
from app.models.class_reporting import ClassIssueReport
from app.models.department import Department
from app.models.student import Student
from app.models.user import User, UserRole
from app.repositories.academic_year_repo import AcademicYearRepository
from app.repositories.audit_log_repo import AuditLogRepository
from app.repositories.department_repo import DepartmentRepository
from app.repositories.student_repo import StudentRepository
from app.repositories.user_repo import UserRepository
from app.schemas.common import PaginatedResponse
from app.schemas.student import (
    CsvRowError,
    StudentCreate,
    StudentCsvImportRequest,
    StudentCsvImportResponse,
    StudentOut,
    StudentUpdate,
)

REQUIRED_CSV_COLUMNS = {
    "register_number",
    "full_name",
    "email",
    "phone",
    "department_code",
    "academic_year",
    "semester_number",
    "current_year",
    "section",
    "admission_year",
}


class StudentService:
    def __init__(self) -> None:
        self.repo = StudentRepository()
        self.user_repo = UserRepository()
        self.dept_repo = DepartmentRepository()
        self.ay_repo = AcademicYearRepository()
        self.audit_repo = AuditLogRepository()

    def _to_out(self, student: Student) -> StudentOut:
        return StudentOut(
            id=student.id,
            user_id=student.user_id,
            register_number=student.register_number,
            full_name=student.full_name,
            email=student.email,
            phone=student.phone,
            department_id=student.department_id,
            department_code=student.department.code,
            department_name=student.department.name,
            academic_year_id=student.academic_year_id,
            academic_year_name=student.academic_year.name,
            semester_id=student.semester_id,
            semester_number=student.semester.number,
            semester_name=student.semester.name,
            current_year=student.current_year,
            section=student.section,
            admission_year=student.admission_year,
            graduation_year=student.graduation_year or (student.admission_year + 4),
            batch_academic_year=(
                student.batch_academic_year
                or f"{student.admission_year}-{student.admission_year + 4}"
            ),
            is_active=student.is_active,
            created_at=student.created_at,
            updated_at=student.updated_at,
        )

    def _validate_academic_refs(
        self,
        db: Session,
        *,
        department_id: uuid.UUID,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID,
    ) -> tuple[Department, AcademicYear, Semester]:
        department = self.dept_repo.get_by_id(db, department_id)
        if department is None:
            raise NotFoundError("Selected department was not found.")
        if not department.is_active:
            raise BadRequestError("Cannot assign student to an inactive department.")

        academic_year = self.ay_repo.get_by_id(db, academic_year_id)
        if academic_year is None:
            raise NotFoundError("Selected academic year was not found.")

        semester = self.ay_repo.get_semester_by_id(db, semester_id)
        if semester is None or semester.academic_year_id != academic_year.id:
            raise BadRequestError("Selected semester does not belong to the chosen academic year.")

        return department, academic_year, semester

    def list_students(
        self,
        db: Session,
        *,
        search: str | None = None,
        department_id: uuid.UUID | None = None,
        academic_year_id: uuid.UUID | None = None,
        semester_id: uuid.UUID | None = None,
        current_year: int | None = None,
        section: str | None = None,
        batch_academic_year: str | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> PaginatedResponse[StudentOut]:
        items, total = self.repo.list_paginated(
            db,
            search=search,
            department_id=department_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            current_year=current_year,
            section=section,
            batch_academic_year=batch_academic_year,
            is_active=is_active,
            page=page,
            page_size=page_size,
        )
        return PaginatedResponse.create(
            items=[self._to_out(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_student_profile(
        self,
        db: Session,
        student_pk: uuid.UUID,
        actor: User,
    ) -> StudentOut:
        student = self.repo.get_by_id(db, student_pk)
        if student is None:
            raise NotFoundError("Student profile not found.")
        if actor.role != UserRole.HOD and student.user_id != actor.id:
            raise ForbiddenError("You can only view your own student profile.")
        return self._to_out(student)

    def create_student(
        self,
        db: Session,
        payload: StudentCreate,
        actor: User,
    ) -> StudentOut:
        normalized_email = payload.email.strip().lower()
        if self.repo.get_by_register_number(db, payload.register_number) is not None:
            raise ConflictError(
                f"Register number '{payload.register_number}' is already registered."
            )
        if (
            self.user_repo.get_by_email(db, normalized_email) is not None
            or self.repo.get_by_email(db, normalized_email) is not None
        ):
            raise ConflictError(f"Email '{normalized_email}' is already registered.")

        department, _, _ = self._validate_academic_refs(
            db,
            department_id=payload.department_id,
            academic_year_id=payload.academic_year_id,
            semester_id=payload.semester_id,
        )

        user = self.user_repo.create(
            db,
            email=normalized_email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            role=UserRole.STUDENT,
            is_active=payload.is_active,
        )

        student = Student(
            user_id=user.id,
            department_id=payload.department_id,
            academic_year_id=payload.academic_year_id,
            semester_id=payload.semester_id,
            register_number=payload.register_number,
            full_name=payload.full_name.strip(),
            email=normalized_email,
            phone=payload.phone.strip(),
            current_year=payload.current_year,
            section=payload.section,
            admission_year=payload.admission_year,
            graduation_year=payload.admission_year + 4,
            batch_academic_year=f"{payload.admission_year}-{payload.admission_year + 4}",
            is_active=payload.is_active,
        )
        db.add(student)
        db.flush()

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="STUDENT_CREATED",
            entity_type="student",
            entity_id=str(student.id),
            summary=(
                f"Provisioned student {student.register_number} ({student.full_name}) "
                f"in {department.code}"
            ),
            details={"register_number": student.register_number, "department_code": department.code},
        )
        db.commit()
        created = self.repo.get_by_id(db, student.id)
        return self._to_out(created)  # type: ignore[arg-type]

    def update_student(
        self,
        db: Session,
        student_pk: uuid.UUID,
        payload: StudentUpdate,
        actor: User,
    ) -> StudentOut:
        student = self.repo.get_by_id(db, student_pk)
        if student is None:
            raise NotFoundError("Student profile not found.")

        updates = payload.model_dump(exclude_unset=True)

        if "register_number" in updates and updates["register_number"] is not None:
            existing_reg = self.repo.get_by_register_number(db, updates["register_number"])
            if existing_reg is not None and existing_reg.id != student.id:
                raise ConflictError(
                    f"Register number '{updates['register_number']}' is already registered."
                )
            student.register_number = updates["register_number"]

        if "email" in updates and updates["email"] is not None:
            normalized_email = updates["email"].strip().lower()
            existing_user = self.user_repo.get_by_email(db, normalized_email)
            if existing_user is not None and existing_user.id != student.user_id:
                raise ConflictError(f"Email '{normalized_email}' is already registered.")
            student.email = normalized_email
            student.user.email = normalized_email

        if "full_name" in updates and updates["full_name"] is not None:
            cleaned_name = updates["full_name"].strip()
            student.full_name = cleaned_name
            student.user.full_name = cleaned_name

        if "phone" in updates and updates["phone"] is not None:
            student.phone = updates["phone"].strip()

        next_dept = updates.get("department_id", student.department_id)
        next_ay = updates.get("academic_year_id", student.academic_year_id)
        next_sem = updates.get("semester_id", student.semester_id)
        if any(k in updates for k in ("department_id", "academic_year_id", "semester_id")):
            self._validate_academic_refs(
                db,
                department_id=next_dept,
                academic_year_id=next_ay,
                semester_id=next_sem,
            )
            student.department_id = next_dept
            student.academic_year_id = next_ay
            student.semester_id = next_sem

        if "current_year" in updates and updates["current_year"] is not None:
            student.current_year = updates["current_year"]

        if "section" in updates and updates["section"] is not None:
            student.section = updates["section"]

        if "admission_year" in updates and updates["admission_year"] is not None:
            student.admission_year = updates["admission_year"]
            student.graduation_year = updates["admission_year"] + 4
            student.batch_academic_year = (
                f"{updates['admission_year']}-{updates['admission_year'] + 4}"
            )

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="STUDENT_UPDATED",
            entity_type="student",
            entity_id=str(student.id),
            summary=f"Updated student {student.register_number} ({student.full_name})",
            details={"updated_fields": list(updates.keys())},
        )
        db.commit()
        updated = self.repo.get_by_id(db, student.id)
        return self._to_out(updated)  # type: ignore[arg-type]

    def delete_student(
        self,
        db: Session,
        student_pk: uuid.UUID,
        actor: User,
    ) -> None:
        student = self.repo.get_by_id(db, student_pk)
        if student is None:
            raise NotFoundError("Student profile not found.")

        report_count = int(
            db.scalar(
                select(func.count(ClassIssueReport.id)).where(
                    ClassIssueReport.student_id == student.id
                )
            )
            or 0
        )
        if report_count > 0:
            raise ConflictError(
                f"Cannot delete student '{student.register_number}' because {report_count} class report(s) "
                "are associated with this account. Deactivate/archive the account instead."
            )

        reg_no = student.register_number
        full_name = student.full_name
        user_obj = student.user
        db.delete(student)
        db.flush()
        if user_obj is not None:
            db.delete(user_obj)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="STUDENT_DELETED",
            entity_type="student",
            entity_id=str(student_pk),
            summary=f"Deleted student {reg_no} ({full_name})",
        )
        db.commit()

    def set_status(
        self,
        db: Session,
        student_pk: uuid.UUID,
        is_active: bool,
        actor: User,
    ) -> StudentOut:
        student = self.repo.get_by_id(db, student_pk)
        if student is None:
            raise NotFoundError("Student profile not found.")

        student.is_active = is_active
        student.user.is_active = is_active
        action = "STUDENT_ACTIVATED" if is_active else "STUDENT_DEACTIVATED"
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action=action,
            entity_type="student",
            entity_id=str(student.id),
            summary=(
                f"{'Activated' if is_active else 'Deactivated'} student "
                f"{student.register_number} ({student.full_name})"
            ),
            details={"is_active": is_active},
        )
        db.commit()
        updated = self.repo.get_by_id(db, student.id)
        return self._to_out(updated)  # type: ignore[arg-type]

    def delete_student(
        self,
        db: Session,
        student_pk: uuid.UUID,
        actor: User,
    ) -> None:
        student = self.repo.get_by_id(db, student_pk)
        if student is None:
            raise NotFoundError("Student profile not found.")

        report_count = int(
            db.scalar(
                select(func.count(ClassIssueReport.id)).where(
                    ClassIssueReport.student_id == student.id
                )
            )
            or 0
        )
        if report_count > 0:
            raise ConflictError(
                f"Cannot delete student '{student.register_number}' because {report_count} class report(s) "
                "are associated with this account. Deactivate/archive the account instead."
            )

        reg_no = student.register_number
        full_name = student.full_name
        user_obj = student.user
        db.delete(student)
        db.flush()
        if user_obj is not None:
            db.delete(user_obj)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="STUDENT_DELETED",
            entity_type="student",
            entity_id=str(student_pk),
            summary=f"Deleted student {reg_no} ({full_name})",
        )
        db.commit()

    def import_csv(
        self,
        db: Session,
        payload: StudentCsvImportRequest,
        actor: User,
    ) -> StudentCsvImportResponse:
        reader = csv.DictReader(io.StringIO(payload.csv_content.strip()))
        if not reader.fieldnames:
            raise BadRequestError("CSV file is empty or missing a header row.")

        normalized_headers = {h.strip().lower() for h in reader.fieldnames if h}
        missing_headers = sorted(REQUIRED_CSV_COLUMNS - normalized_headers)
        if missing_headers:
            raise BadRequestError(
                f"CSV is missing required columns: {', '.join(missing_headers)}"
            )

        rows = list(reader)
        if not rows:
            raise BadRequestError("CSV contains headers but no student rows.")

        # Preload reference lookups for validation
        departments_by_code = {
            dept.code.upper(): dept
            for dept in db.scalars(select(Department)).all()
        }
        academic_years = self.ay_repo.list_all(db)
        years_by_name = {ay.name.strip(): ay for ay in academic_years}
        existing_emails = {
            e.lower() for e in db.scalars(select(func.lower(User.email))).all()
        }
        existing_regs = {
            r.upper() for r in db.scalars(select(func.upper(Student.register_number))).all()
        }

        seen_regs_in_file: set[str] = set()
        seen_emails_in_file: set[str] = set()
        valid_records: list[dict] = []
        errors: list[CsvRowError] = []

        for row_idx, raw_row in enumerate(rows, start=2):
            row = {
                (k.strip().lower() if k else ""): (v.strip() if v else "")
                for k, v in raw_row.items()
            }
            reg = row.get("register_number", "").upper()
            email = row.get("email", "").lower()

            def add_error(reason: str) -> None:
                errors.append(
                    CsvRowError(
                        row_number=row_idx,
                        register_number=reg or None,
                        email=email or None,
                        reason=reason,
                    )
                )

            missing_vals = [col for col in REQUIRED_CSV_COLUMNS if not row.get(col)]
            if missing_vals:
                add_error(f"Missing required field(s): {', '.join(sorted(missing_vals))}")
                continue

            try:
                email = validate_email(email, check_deliverability=False).normalized.lower()
            except EmailNotValidError as exc:
                add_error(f"Invalid email '{email}': {exc}")
                continue

            if reg in seen_regs_in_file:
                add_error(f"Duplicate register number '{reg}' inside CSV file.")
                continue
            if reg in existing_regs:
                add_error(f"Duplicate register number '{reg}' already exists in database.")
                continue

            if email in seen_emails_in_file:
                add_error(f"Duplicate email '{email}' inside CSV file.")
                continue
            if email in existing_emails:
                add_error(f"Email '{email}' already exists in database.")
                continue

            dept = departments_by_code.get(row["department_code"].upper())
            if dept is None or not dept.is_active:
                add_error(f"Active department '{row['department_code']}' not found.")
                continue

            ay = years_by_name.get(row["academic_year"])
            if ay is None:
                add_error(f"Academic year '{row['academic_year']}' not found.")
                continue

            try:
                sem_num = int(row["semester_number"])
                curr_year = int(row["current_year"])
                adm_year = int(row["admission_year"])
            except ValueError:
                add_error("semester_number, current_year, and admission_year must be integers.")
                continue

            semester = next((s for s in ay.semesters if s.number == sem_num), None)
            if semester is None:
                add_error(
                    f"Semester {sem_num} does not exist in academic year '{ay.name}'."
                )
                continue

            if not (1 <= curr_year <= 6):
                add_error("current_year must be between 1 and 6.")
                continue

            row_password = row.get("password") or payload.default_password
            if not row_password or len(row_password) < 8:
                add_error(
                    "Password must be at least 8 characters (via CSV 'password' column or default password)."
                )
                continue

            seen_regs_in_file.add(reg)
            seen_emails_in_file.add(email)
            valid_records.append(
                {
                    "register_number": reg,
                    "full_name": row["full_name"],
                    "email": email,
                    "phone": row["phone"],
                    "department_id": dept.id,
                    "academic_year_id": ay.id,
                    "semester_id": semester.id,
                    "current_year": curr_year,
                    "section": row["section"].upper(),
                    "admission_year": adm_year,
                    "password": row_password,
                }
            )

        if errors and not payload.skip_invalid:
            return StudentCsvImportResponse(
                total_rows=len(rows),
                imported_count=0,
                failed_count=len(errors),
                errors=errors,
            )

        for item in valid_records:
            user = self.user_repo.create(
                db,
                email=item["email"],
                full_name=item["full_name"],
                password_hash=hash_password(item["password"]),
                role=UserRole.STUDENT,
                is_active=True,
            )
            db.add(
                Student(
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
            )

        if valid_records:
            self.audit_repo.create(
                db,
                actor_user_id=actor.id,
                action="STUDENT_BULK_IMPORTED",
                entity_type="student",
                entity_id=None,
                summary=f"Bulk imported {len(valid_records)} student(s) via CSV",
                details={
                    "imported_count": len(valid_records),
                    "failed_count": len(errors),
                },
            )
            db.commit()

        return StudentCsvImportResponse(
            total_rows=len(rows),
            imported_count=len(valid_records),
            failed_count=len(errors),
            errors=errors,
        )
