import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.class_reporting import ClassIssueReport, SessionIncident
from app.models.department import Department
from app.models.leave_sub import LeaveApplication
from app.models.section import Section
from app.models.subject import Subject
from app.models.timetable import Timetable
from app.models.user import User, UserRole
from app.repositories.audit_log_repo import AuditLogRepository
from app.repositories.department_repo import DepartmentRepository
from app.repositories.user_repo import UserRepository
from app.schemas.common import PaginatedResponse
from app.schemas.department import (
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    HodCandidateOut,
)


class DepartmentService:
    def __init__(self) -> None:
        self.repo = DepartmentRepository()
        self.user_repo = UserRepository()
        self.audit_repo = AuditLogRepository()

    def _to_out(
        self,
        dept: Department,
        faculty_count: int = 0,
        student_count: int = 0,
    ) -> DepartmentOut:
        return DepartmentOut(
            id=dept.id,
            code=dept.code,
            name=dept.name,
            hod_user_id=dept.hod_user_id,
            hod_name=dept.hod_user.full_name if dept.hod_user else None,
            hod_email=dept.hod_user.email if dept.hod_user else None,
            faculty_count=faculty_count,
            student_count=student_count,
            is_active=dept.is_active,
            created_at=dept.created_at,
            updated_at=dept.updated_at,
        )

    def _validate_hod_assignment(self, db: Session, hod_user_id: uuid.UUID | None) -> None:
        if hod_user_id is None:
            return
        hod = self.user_repo.get_by_id(db, hod_user_id)
        if hod is None:
            raise NotFoundError("Selected HOD account was not found.")
        if hod.role != UserRole.HOD:
            raise BadRequestError("Assigned department head must have the HOD role.")
        if not hod.is_active:
            raise BadRequestError("Cannot assign a deactivated HOD account to a department.")

    def list_hod_candidates(self, db: Session) -> list[HodCandidateOut]:
        users = self.user_repo.list_by_role(db, UserRole.HOD, only_active=True)
        return [HodCandidateOut.model_validate(user) for user in users]

    def list_departments(
        self,
        db: Session,
        *,
        search: str | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> PaginatedResponse[DepartmentOut]:
        items, total, faculty_counts, student_counts = self.repo.list_paginated(
            db,
            search=search,
            is_active=is_active,
            page=page,
            page_size=page_size,
        )
        serialized = [
            self._to_out(
                dept,
                faculty_count=faculty_counts.get(dept.id, 0),
                student_count=student_counts.get(dept.id, 0),
            )
            for dept in items
        ]
        return PaginatedResponse.create(
            items=serialized,
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_department(self, db: Session, department_id: uuid.UUID) -> DepartmentOut:
        dept = self.repo.get_by_id(db, department_id)
        if dept is None:
            raise NotFoundError("Department not found.")
        faculty_count, student_count = self.repo.count_dependencies(db, dept.id)
        return self._to_out(dept, faculty_count=faculty_count, student_count=student_count)

    def create_department(
        self,
        db: Session,
        payload: DepartmentCreate,
        actor: User,
    ) -> DepartmentOut:
        if self.repo.get_by_code(db, payload.code) is not None:
            raise ConflictError(f"Department code '{payload.code}' already exists.")
        if self.repo.get_by_name(db, payload.name) is not None:
            raise ConflictError(f"Department name '{payload.name}' already exists.")

        self._validate_hod_assignment(db, payload.hod_user_id)

        dept = Department(
            code=payload.code,
            name=payload.name,
            hod_user_id=payload.hod_user_id,
            is_active=payload.is_active,
        )
        db.add(dept)
        db.flush()

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="DEPARTMENT_CREATED",
            entity_type="department",
            entity_id=str(dept.id),
            summary=f"Created department {dept.code} — {dept.name}",
            details={"code": dept.code, "name": dept.name},
        )
        db.commit()
        created = self.repo.get_by_id(db, dept.id)
        return self._to_out(created)  # type: ignore[arg-type]

    def update_department(
        self,
        db: Session,
        department_id: uuid.UUID,
        payload: DepartmentUpdate,
        actor: User,
    ) -> DepartmentOut:
        dept = self.repo.get_by_id(db, department_id)
        if dept is None:
            raise NotFoundError("Department not found.")

        updates = payload.model_dump(exclude_unset=True)

        if "code" in updates and updates["code"] is not None:
            existing_code = self.repo.get_by_code(db, updates["code"])
            if existing_code is not None and existing_code.id != dept.id:
                raise ConflictError(f"Department code '{updates['code']}' already exists.")
            dept.code = updates["code"]

        if "name" in updates and updates["name"] is not None:
            existing_name = self.repo.get_by_name(db, updates["name"])
            if existing_name is not None and existing_name.id != dept.id:
                raise ConflictError(f"Department name '{updates['name']}' already exists.")
            dept.name = updates["name"]

        if "hod_user_id" in updates:
            self._validate_hod_assignment(db, updates["hod_user_id"])
            dept.hod_user_id = updates["hod_user_id"]

        if "is_active" in updates and updates["is_active"] is not None:
            dept.is_active = updates["is_active"]

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="DEPARTMENT_UPDATED",
            entity_type="department",
            entity_id=str(dept.id),
            summary=f"Updated department {dept.code} — {dept.name}",
            details={"updated_fields": list(updates.keys())},
        )
        db.commit()
        return self.get_department(db, dept.id)

    def delete_department(
        self,
        db: Session,
        department_id: uuid.UUID,
        actor: User,
    ) -> None:
        dept = self.repo.get_by_id(db, department_id)
        if dept is None:
            raise NotFoundError("Department not found.")

        faculty_count, student_count = self.repo.count_dependencies(db, dept.id)
        section_count = int(
            db.scalar(select(func.count(Section.id)).where(Section.department_id == dept.id)) or 0
        )
        subject_count = int(
            db.scalar(select(func.count(Subject.id)).where(Subject.department_id == dept.id)) or 0
        )
        tt_count = int(
            db.scalar(select(func.count(Timetable.id)).where(Timetable.department_id == dept.id))
            or 0
        )
        leave_count = int(
            db.scalar(
                select(func.count(LeaveApplication.id)).where(
                    LeaveApplication.department_id == dept.id
                )
            )
            or 0
        )
        report_count = int(
            db.scalar(
                select(func.count(ClassIssueReport.id)).where(
                    ClassIssueReport.department_id == dept.id
                )
            )
            or 0
        ) + int(
            db.scalar(
                select(func.count(SessionIncident.id)).where(
                    SessionIncident.department_id == dept.id
                )
            )
            or 0
        )

        reasons: list[str] = []
        if faculty_count > 0:
            reasons.append(f"{faculty_count} faculty member(s)")
        if student_count > 0:
            reasons.append(f"{student_count} student(s)")
        if section_count > 0:
            reasons.append(f"{section_count} section(s)")
        if subject_count > 0:
            reasons.append(f"{subject_count} subject(s)")
        if tt_count > 0:
            reasons.append(f"{tt_count} timetable(s)")
        if leave_count > 0:
            reasons.append(f"{leave_count} leave application(s)")
        if report_count > 0:
            reasons.append(f"{report_count} class report(s)")
        if reasons:
            raise ConflictError(
                f"Cannot delete department '{dept.code}' because {', '.join(reasons)} reference it. "
                "Deactivate/archive the department instead."
            )

        code = dept.code
        name = dept.name
        db.delete(dept)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="DEPARTMENT_DELETED",
            entity_type="department",
            entity_id=str(department_id),
            summary=f"Deleted department {code} — {name}",
            details={"code": code, "name": name},
        )
        db.commit()
