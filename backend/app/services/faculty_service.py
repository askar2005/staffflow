import re
import secrets
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.security import hash_password
from app.models.class_reporting import ClassIssueReport, ComplaintFacultyResponse
from app.models.department import Department
from app.models.leave_sub import LeaveAffectedSession, LeaveApplication, SubstituteAssignment
from app.models.staff import (
    EmploymentStatus,
    Staff,
    StaffQualification,
    StaffSubjectEligibility,
)
from app.models.timetable import TimetableSession
from app.models.user import User, UserRole
from app.repositories.audit_log_repo import AuditLogRepository
from app.repositories.department_repo import DepartmentRepository
from app.repositories.staff_repo import StaffRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import QualificationInfo, SubjectEligibilityInfo
from app.schemas.common import PaginatedResponse
from app.schemas.faculty import (
    FacultyCreate,
    FacultyDetailOut,
    FacultyListItemOut,
    FacultyUpdate,
)


class FacultyService:
    def __init__(self) -> None:
        self.repo = StaffRepository()
        self.user_repo = UserRepository()
        self.dept_repo = DepartmentRepository()
        self.audit_repo = AuditLogRepository()

    def _to_list_item(self, staff: Staff) -> FacultyListItemOut:
        primary_qual = next(
            (q for q in staff.qualifications if q.is_primary),
            staff.qualifications[0] if staff.qualifications else None,
        )
        return FacultyListItemOut(
            id=staff.id,
            user_id=staff.user_id,
            staff_id=staff.staff_id,
            full_name=staff.full_name,
            email=staff.email,
            phone=staff.phone,
            department_id=staff.department_id,
            department_code=staff.department.code,
            department_name=staff.department.name,
            designation=staff.designation,
            employment_status=staff.employment_status,
            max_weekly_workload=staff.max_weekly_workload,
            primary_qualification=primary_qual.qualification if primary_qual else None,
            primary_specialization=primary_qual.specialization if primary_qual else None,
            subject_count=len(staff.subject_eligibilities),
            is_active=staff.is_active,
            created_at=staff.created_at,
            updated_at=staff.updated_at,
        )

    def _to_detail(self, staff: Staff) -> FacultyDetailOut:
        base = self._to_list_item(staff)
        return FacultyDetailOut(
            **base.model_dump(),
            qualifications=[QualificationInfo.model_validate(q) for q in staff.qualifications],
            subject_eligibilities=[
                SubjectEligibilityInfo.model_validate(s) for s in staff.subject_eligibilities
            ],
        )

    def list_faculty(
        self,
        db: Session,
        *,
        search: str | None = None,
        department_id: uuid.UUID | None = None,
        employment_status: EmploymentStatus | None = None,
        qualification: str | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> PaginatedResponse[FacultyListItemOut]:
        items, total = self.repo.list_paginated(
            db,
            search=search,
            department_id=department_id,
            employment_status=employment_status,
            qualification=qualification,
            is_active=is_active,
            page=page,
            page_size=page_size,
        )
        return PaginatedResponse.create(
            items=[self._to_list_item(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_faculty_profile(
        self,
        db: Session,
        staff_pk: uuid.UUID,
        actor: User,
    ) -> FacultyDetailOut:
        staff = self.repo.get_by_id(db, staff_pk)
        if staff is None:
            raise NotFoundError("Faculty profile not found.")
        if actor.role != UserRole.HOD and staff.user_id != actor.id:
            raise ForbiddenError("You can only view your own faculty profile.")
        return self._to_detail(staff)

    def create_faculty(
        self,
        db: Session,
        payload: FacultyCreate,
        actor: User,
    ) -> FacultyDetailOut:
        if self.repo.get_by_staff_id(db, payload.staff_id) is not None:
            raise ConflictError(f"Staff ID '{payload.staff_id}' is already assigned.")

        if payload.email:
            normalized_email = payload.email.strip().lower()
            if (
                self.user_repo.get_by_email(db, normalized_email) is not None
                or self.repo.get_by_email(db, normalized_email) is not None
            ):
                raise ConflictError(f"Email '{normalized_email}' is already registered.")
        else:
            slug = re.sub(r"[^a-z0-9]+", "", payload.staff_id.lower()) or "faculty"
            candidate = f"{slug}@faculty.staffflow.local"
            suffix = 1
            while (
                self.user_repo.get_by_email(db, candidate) is not None
                or self.repo.get_by_email(db, candidate) is not None
            ):
                suffix += 1
                candidate = f"{slug}{suffix}@faculty.staffflow.local"
            normalized_email = candidate

        phone_value = (
            payload.phone.strip()
            if payload.phone and payload.phone.strip()
            else "Not Provided"
        )
        raw_password = (
            payload.password
            if payload.password
            else secrets.token_urlsafe(16)
        )

        department = self.dept_repo.get_by_id(db, payload.department_id)
        if department is None:
            raise NotFoundError("Selected department was not found.")
        if not department.is_active:
            raise BadRequestError("Cannot assign faculty to an inactive department.")

        seen_subjects: set[str] = set()
        for subj in payload.subject_eligibilities:
            if subj.subject_code in seen_subjects:
                raise BadRequestError(
                    f"Duplicate subject eligibility code '{subj.subject_code}' in request."
                )
            seen_subjects.add(subj.subject_code)

        user = self.user_repo.create(
            db,
            email=normalized_email,
            full_name=payload.full_name,
            password_hash=hash_password(raw_password),
            role=UserRole.FACULTY,
            is_active=payload.is_active,
        )

        staff = Staff(
            user_id=user.id,
            department_id=department.id,
            staff_id=payload.staff_id,
            full_name=payload.full_name.strip(),
            email=normalized_email,
            phone=phone_value,
            designation=payload.designation.strip(),
            employment_status=payload.employment_status,
            max_weekly_workload=payload.max_weekly_workload,
            is_active=payload.is_active,
        )
        db.add(staff)
        db.flush()

        for idx, qual in enumerate(payload.qualifications):
            db.add(
                StaffQualification(
                    staff_id=staff.id,
                    qualification=qual.qualification.strip(),
                    specialization=qual.specialization.strip(),
                    institution=qual.institution.strip() if qual.institution else None,
                    year_of_passing=qual.year_of_passing,
                    is_primary=qual.is_primary if idx == 0 or qual.is_primary else False,
                )
            )

        for subj in payload.subject_eligibilities:
            db.add(
                StaffSubjectEligibility(
                    staff_id=staff.id,
                    subject_code=subj.subject_code,
                    subject_name=subj.subject_name.strip(),
                    semester_number=subj.semester_number,
                )
            )

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="FACULTY_CREATED",
            entity_type="staff",
            entity_id=str(staff.id),
            summary=f"Provisioned faculty {staff.staff_id} ({staff.full_name}) in {department.code}",
            details={"staff_id": staff.staff_id, "department_code": department.code},
        )
        db.commit()
        created = self.repo.get_by_id(db, staff.id)
        return self._to_detail(created)  # type: ignore[arg-type]

    def update_faculty(
        self,
        db: Session,
        staff_pk: uuid.UUID,
        payload: FacultyUpdate,
        actor: User,
    ) -> FacultyDetailOut:
        staff = self.repo.get_by_id(db, staff_pk)
        if staff is None:
            raise NotFoundError("Faculty profile not found.")

        updates = payload.model_dump(exclude_unset=True)

        if "staff_id" in updates and updates["staff_id"] is not None:
            existing = self.repo.get_by_staff_id(db, updates["staff_id"])
            if existing is not None and existing.id != staff.id:
                raise ConflictError(f"Staff ID '{updates['staff_id']}' is already assigned.")
            staff.staff_id = updates["staff_id"]

        if "email" in updates and updates["email"] is not None:
            normalized_email = updates["email"].strip().lower()
            existing_user = self.user_repo.get_by_email(db, normalized_email)
            if existing_user is not None and existing_user.id != staff.user_id:
                raise ConflictError(f"Email '{normalized_email}' is already registered.")
            staff.email = normalized_email
            staff.user.email = normalized_email

        if "full_name" in updates and updates["full_name"] is not None:
            cleaned_name = updates["full_name"].strip()
            staff.full_name = cleaned_name
            staff.user.full_name = cleaned_name

        if "phone" in updates and updates["phone"] is not None:
            staff.phone = updates["phone"].strip()

        if "department_id" in updates and updates["department_id"] is not None:
            department = self.dept_repo.get_by_id(db, updates["department_id"])
            if department is None:
                raise NotFoundError("Selected department was not found.")
            if not department.is_active:
                raise BadRequestError("Cannot assign faculty to an inactive department.")
            staff.department_id = department.id

        if "designation" in updates and updates["designation"] is not None:
            staff.designation = updates["designation"].strip()

        if "employment_status" in updates and updates["employment_status"] is not None:
            staff.employment_status = updates["employment_status"]

        if "max_weekly_workload" in updates and updates["max_weekly_workload"] is not None:
            staff.max_weekly_workload = updates["max_weekly_workload"]

        if payload.qualifications is not None:
            if len(payload.qualifications) == 0:
                raise BadRequestError("At least one qualification record is required.")
            staff.qualifications.clear()
            db.flush()
            for idx, qual in enumerate(payload.qualifications):
                staff.qualifications.append(
                    StaffQualification(
                        qualification=qual.qualification.strip(),
                        specialization=qual.specialization.strip(),
                        institution=qual.institution.strip() if qual.institution else None,
                        year_of_passing=qual.year_of_passing,
                        is_primary=qual.is_primary if idx == 0 or qual.is_primary else False,
                    )
                )

        if payload.subject_eligibilities is not None:
            seen_subjects: set[str] = set()
            for subj in payload.subject_eligibilities:
                if subj.subject_code in seen_subjects:
                    raise BadRequestError(
                        f"Duplicate subject eligibility code '{subj.subject_code}' in request."
                    )
                seen_subjects.add(subj.subject_code)
            staff.subject_eligibilities.clear()
            db.flush()
            for subj in payload.subject_eligibilities:
                staff.subject_eligibilities.append(
                    StaffSubjectEligibility(
                        subject_code=subj.subject_code,
                        subject_name=subj.subject_name.strip(),
                        semester_number=subj.semester_number,
                    )
                )

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="FACULTY_UPDATED",
            entity_type="staff",
            entity_id=str(staff.id),
            summary=f"Updated faculty profile {staff.staff_id} ({staff.full_name})",
            details={"updated_fields": list(updates.keys())},
        )
        db.commit()
        updated = self.repo.get_by_id(db, staff.id)
        return self._to_detail(updated)  # type: ignore[arg-type]

    def set_status(
        self,
        db: Session,
        staff_pk: uuid.UUID,
        is_active: bool,
        actor: User,
    ) -> FacultyDetailOut:
        staff = self.repo.get_by_id(db, staff_pk)
        if staff is None:
            raise NotFoundError("Faculty profile not found.")

        staff.is_active = is_active
        staff.user.is_active = is_active
        action = "FACULTY_ACTIVATED" if is_active else "FACULTY_DEACTIVATED"
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action=action,
            entity_type="staff",
            entity_id=str(staff.id),
            summary=f"{'Activated' if is_active else 'Deactivated'} faculty {staff.staff_id} ({staff.full_name})",
            details={"is_active": is_active},
        )
        db.commit()
        updated = self.repo.get_by_id(db, staff.id)
        return self._to_detail(updated)  # type: ignore[arg-type]

    def delete_faculty(
        self,
        db: Session,
        staff_pk: uuid.UUID,
        actor: User,
    ) -> None:
        staff = self.repo.get_by_id(db, staff_pk)
        if staff is None:
            raise NotFoundError("Faculty profile not found.")

        tt_count = int(
            db.scalar(
                select(func.count(TimetableSession.id)).where(
                    TimetableSession.staff_id == staff.id
                )
            )
            or 0
        )
        leave_count = int(
            db.scalar(
                select(func.count(LeaveApplication.id)).where(
                    LeaveApplication.staff_id == staff.id
                )
            )
            or 0
        ) + int(
            db.scalar(
                select(func.count(LeaveAffectedSession.id)).where(
                    LeaveAffectedSession.original_staff_id == staff.id
                )
            )
            or 0
        )
        sub_count = int(
            db.scalar(
                select(func.count(SubstituteAssignment.id)).where(
                    (SubstituteAssignment.original_staff_id == staff.id)
                    | (SubstituteAssignment.substitute_staff_id == staff.id)
                )
            )
            or 0
        )
        report_count = int(
            db.scalar(
                select(func.count(ClassIssueReport.id)).where(
                    (ClassIssueReport.original_staff_id == staff.id)
                    | (ClassIssueReport.effective_staff_id == staff.id)
                )
            )
            or 0
        ) + int(
            db.scalar(
                select(func.count(ComplaintFacultyResponse.id)).where(
                    ComplaintFacultyResponse.staff_id == staff.id
                )
            )
            or 0
        )
        hod_dept_count = int(
            db.scalar(
                select(func.count(Department.id)).where(
                    Department.hod_user_id == staff.user_id
                )
            )
            or 0
        )

        reasons: list[str] = []
        if tt_count > 0:
            reasons.append(f"{tt_count} timetable session(s)")
        if leave_count > 0:
            reasons.append(f"{leave_count} leave record(s)")
        if sub_count > 0:
            reasons.append(f"{sub_count} substitution record(s)")
        if report_count > 0:
            reasons.append(f"{report_count} class report/response record(s)")
        if hod_dept_count > 0:
            reasons.append(f"{hod_dept_count} department HOD assignment(s)")
        if reasons:
            raise ConflictError(
                f"Cannot delete faculty '{staff.full_name}' because {', '.join(reasons)} reference them. "
                "Deactivate/archive the account instead."
            )

        staff_code = staff.staff_id
        staff_name = staff.full_name
        user_obj = staff.user
        db.delete(staff)
        db.flush()
        if user_obj is not None:
            db.delete(user_obj)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="FACULTY_DELETED",
            entity_type="staff",
            entity_id=str(staff_pk),
            summary=f"Deleted faculty {staff_code} ({staff_name})",
        )
        db.commit()
