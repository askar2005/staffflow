import re
import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.department import Department
from app.models.staff import EmploymentStatus, Staff
from app.models.student import Student
from app.models.user import User, UserRole
from app.repositories.academic_year_repo import AcademicYearRepository
from app.repositories.audit_log_repo import AuditLogRepository
from app.repositories.department_repo import DepartmentRepository
from app.repositories.staff_repo import StaffRepository
from app.repositories.student_repo import StudentRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    AuthenticatedUserResponse,
    LoginRequest,
    PublicDepartmentOption,
    QualificationInfo,
    RegisterRequest,
    RegisterResponse,
    StaffProfileSummary,
    StudentAcademicPreviewResponse,
    StudentProfileSummary,
    SubjectEligibilityInfo,
    TokenResponse,
    UserSummary,
)
from app.services.student_academic_service import StudentAcademicService


class AuthService:
    def __init__(self) -> None:
        self.user_repo = UserRepository()
        self.dept_repo = DepartmentRepository()
        self.staff_repo = StaffRepository()
        self.student_repo = StudentRepository()
        self.ay_repo = AcademicYearRepository()
        self.audit_repo = AuditLogRepository()
        self.student_academic = StudentAcademicService()

    def get_student_academic_preview(
        self, db: Session, current_year: int
    ) -> StudentAcademicPreviewResponse:
        resolved = self.student_academic.resolve_academic_context(db, current_year)
        return StudentAcademicPreviewResponse(
            course_duration_years=resolved.course_duration_years,
            current_year=resolved.current_year,
            admission_year=resolved.admission_year,
            graduation_year=resolved.graduation_year,
            batch_academic_year=resolved.batch_academic_year,
            academic_year_id=resolved.academic_year.id,
            academic_year_name=resolved.academic_year.name,
            semester_id=resolved.semester.id,
            semester_number=resolved.semester.number,
            semester_name=resolved.semester.name,
        )

    def list_public_departments(self, db: Session) -> list[PublicDepartmentOption]:
        stmt = (
            select(Department)
            .where(Department.is_active.is_(True))
            .order_by(Department.name.asc())
        )
        departments = list(db.scalars(stmt).all())
        return [PublicDepartmentOption.model_validate(d) for d in departments]

    def _resolve_or_create_department(
        self,
        db: Session,
        department_id: uuid.UUID | None,
        department_name: str | None,
    ) -> Department:
        if department_id is not None:
            dept = self.dept_repo.get_by_id(db, department_id)
            if dept is None:
                raise NotFoundError("Selected department was not found.")
            if not dept.is_active:
                raise BadRequestError("Selected department is inactive.")
            return dept

        raw = (department_name or "").strip()
        by_code = self.dept_repo.get_by_code(db, raw)
        if by_code is not None:
            if not by_code.is_active:
                raise BadRequestError("Selected department is inactive.")
            return by_code

        by_name = self.dept_repo.get_by_name(db, raw)
        if by_name is not None:
            if not by_name.is_active:
                raise BadRequestError("Selected department is inactive.")
            return by_name

        # Derive a clean unique department code (uppercase letters/digits up to 12 chars)
        alnum = re.sub(r"[^A-Za-z0-9 ]+", "", raw).strip()
        words = [w for w in alnum.split() if w]
        if len(words) == 1:
            base_code = words[0][:8].upper()
        elif len(words) > 1:
            initials = "".join(w[0] for w in words[:6]).upper()
            base_code = initials if len(initials) >= 2 else "".join(words)[:8].upper()
        else:
            base_code = "DEPT"

        candidate_code = base_code
        suffix = 1
        while self.dept_repo.get_by_code(db, candidate_code) is not None:
            suffix += 1
            candidate_code = f"{base_code[:9]}{suffix}"

        dept = Department(
            code=candidate_code,
            name=raw,
            is_active=True,
        )
        db.add(dept)
        db.flush()
        return dept

    def _generate_unique_staff_id(self, db: Session, dept_code: str) -> str:
        prefix = f"FAC-{dept_code[:4].upper()}"
        count = int(db.scalar(select(func.count(Staff.id))) or 0) + 1
        candidate = f"{prefix}-{count:03d}"
        while self.staff_repo.get_by_staff_id(db, candidate) is not None:
            count += 1
            candidate = f"{prefix}-{count:03d}"
        return candidate

    def _generate_unique_register_number(self, db: Session, dept_code: str) -> str:
        year_short = str(date.today().year)[-2:]
        prefix = f"{year_short}{dept_code[:4].upper()}"
        count = int(db.scalar(select(func.count(Student.id))) or 0) + 1
        candidate = f"{prefix}{count:03d}"
        while self.student_repo.get_by_register_number(db, candidate) is not None:
            count += 1
            candidate = f"{prefix}{count:03d}"
        return candidate

    def register(
        self,
        db: Session,
        payload: RegisterRequest,
        ip_address: str | None = None,
    ) -> RegisterResponse:
        normalized_email = payload.email.strip().lower()
        if self.user_repo.get_by_email(db, normalized_email) is not None:
            raise ConflictError("An account with this email already exists.")

        department = self._resolve_or_create_department(
            db,
            department_id=payload.department_id,
            department_name=payload.department_name,
        )

        # Pre-validate student register number and academic context before creating User
        resolved_reg_no: str | None = None
        resolved_academic = None
        if payload.role == UserRole.STUDENT:
            if payload.register_number:
                resolved_reg_no = self.student_academic.normalize_and_validate_register_number(
                    db, payload.register_number
                )
            else:
                resolved_reg_no = self._generate_unique_register_number(db, department.code)

            all_years = self.ay_repo.list_all(db)
            if not all_years:
                curr_year = date.today().year
                created_ay = self.ay_repo.create_with_semesters(
                    db,
                    name=f"{curr_year}-{curr_year + 1}",
                    start_date=date(curr_year, 7, 1),
                    end_date=date(curr_year + 1, 5, 31),
                    is_active=True,
                    is_current=True,
                    semester_count=8,
                )
                created_ay = self.ay_repo.get_by_id(db, created_ay.id)
                if created_ay and created_ay.semesters:
                    created_ay.semesters[0].is_current = True
                    db.flush()
            resolved_academic = self.student_academic.resolve_academic_context(
                db, payload.current_year
            )

        user = self.user_repo.create(
            db,
            email=normalized_email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            role=payload.role,
            is_active=True,
        )

        if payload.role == UserRole.HOD:
            if department.hod_user_id is None:
                department.hod_user_id = user.id
        elif payload.role == UserRole.FACULTY:
            staff_code = self._generate_unique_staff_id(db, department.code)
            db.add(
                Staff(
                    user_id=user.id,
                    department_id=department.id,
                    staff_id=staff_code,
                    full_name=payload.full_name.strip(),
                    email=normalized_email,
                    phone="Not provided",
                    designation="Faculty",
                    employment_status=EmploymentStatus.PERMANENT,
                    max_weekly_workload=18,
                    is_active=True,
                )
            )
        elif payload.role == UserRole.STUDENT:
            assert resolved_academic is not None and resolved_reg_no is not None
            db.add(
                Student(
                    user_id=user.id,
                    department_id=department.id,
                    academic_year_id=resolved_academic.academic_year.id,
                    semester_id=resolved_academic.semester.id,
                    register_number=resolved_reg_no,
                    full_name=payload.full_name.strip(),
                    email=normalized_email,
                    phone="Not provided",
                    current_year=resolved_academic.current_year,
                    section=(payload.section or "A").strip().upper(),
                    admission_year=resolved_academic.admission_year,
                    graduation_year=resolved_academic.graduation_year,
                    batch_academic_year=resolved_academic.batch_academic_year,
                    is_active=True,
                )
            )

        self.audit_repo.create(
            db,
            actor_user_id=user.id,
            action="USER_REGISTERED",
            entity_type="user",
            entity_id=str(user.id),
            summary=f"Created {user.role.value} account for {user.email} ({department.code})",
            details={"role": user.role.value, "department_code": department.code},
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(user)

        return RegisterResponse(
            message=f"{user.role.value} account created successfully. Please sign in.",
            user=UserSummary.model_validate(user),
        )

    def login(
        self,
        db: Session,
        payload: LoginRequest,
        ip_address: str | None = None,
    ) -> TokenResponse:
        user = self.user_repo.get_by_email(db, payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password.")

        if payload.expected_role is not None and user.role != payload.expected_role:
            raise ForbiddenError(
                f"This sign-in portal is restricted to {payload.expected_role.value} accounts."
            )

        if not user.is_active:
            raise ForbiddenError("Your account is deactivated. Please contact administration.")

        self.user_repo.touch_last_login(db, user)
        self.audit_repo.create(
            db,
            actor_user_id=user.id,
            action="USER_LOGIN",
            entity_type="user",
            entity_id=str(user.id),
            summary=f"{user.role.value} user {user.email} signed in",
            details={"role": user.role.value},
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(user)

        settings = get_settings()
        token = create_access_token(subject=str(user.id), role=user.role.value)
        return TokenResponse(
            access_token=token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserSummary.model_validate(user),
        )

    def logout(self, db: Session, user: User, ip_address: str | None = None) -> None:
        self.audit_repo.create(
            db,
            actor_user_id=user.id,
            action="USER_LOGOUT",
            entity_type="user",
            entity_id=str(user.id),
            summary=f"{user.role.value} user {user.email} signed out",
            details={"role": user.role.value},
            ip_address=ip_address,
        )
        db.commit()

    def get_current_profile(self, db: Session, user: User) -> AuthenticatedUserResponse:
        loaded = self.user_repo.get_with_profiles(db, user.id)
        target = loaded or user

        staff_summary: StaffProfileSummary | None = None
        if target.staff_profile is not None:
            staff = target.staff_profile
            staff_summary = StaffProfileSummary(
                id=staff.id,
                staff_id=staff.staff_id,
                department_id=staff.department_id,
                department_code=staff.department.code,
                department_name=staff.department.name,
                full_name=staff.full_name,
                email=staff.email,
                phone=staff.phone,
                designation=staff.designation,
                employment_status=staff.employment_status,
                max_weekly_workload=staff.max_weekly_workload,
                is_active=staff.is_active,
                qualifications=[
                    QualificationInfo.model_validate(q) for q in staff.qualifications
                ],
                subject_eligibilities=[
                    SubjectEligibilityInfo.model_validate(s) for s in staff.subject_eligibilities
                ],
            )

        student_summary: StudentProfileSummary | None = None
        if target.student_profile is not None:
            student = target.student_profile
            student_summary = StudentProfileSummary(
                id=student.id,
                register_number=student.register_number,
                department_id=student.department_id,
                department_code=student.department.code,
                department_name=student.department.name,
                academic_year_id=student.academic_year_id,
                academic_year_name=student.academic_year.name,
                semester_id=student.semester_id,
                semester_number=student.semester.number,
                semester_name=student.semester.name,
                full_name=student.full_name,
                email=student.email,
                phone=student.phone,
                current_year=student.current_year,
                section=student.section,
                admission_year=student.admission_year,
                graduation_year=student.graduation_year or (student.admission_year + 4),
                batch_academic_year=(
                    student.batch_academic_year
                    or f"{student.admission_year}-{student.admission_year + 4}"
                ),
                is_active=student.is_active,
            )

        return AuthenticatedUserResponse(
            user=UserSummary.model_validate(target),
            staff_profile=staff_summary,
            student_profile=student_summary,
        )
