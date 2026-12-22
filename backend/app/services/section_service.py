import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.class_reporting import ClassIssueReport, SessionIncident
from app.models.section import Section
from app.models.student import Student
from app.models.timetable import TimetableSessionSection
from app.models.user import User
from app.repositories.academic_year_repo import AcademicYearRepository
from app.repositories.audit_log_repo import AuditLogRepository
from app.repositories.department_repo import DepartmentRepository
from app.repositories.section_repo import SectionRepository
from app.schemas.common import PaginatedResponse
from app.schemas.section import SectionCreate, SectionOut, SectionUpdate


class SectionService:
    def __init__(self) -> None:
        self.repo = SectionRepository()
        self.dept_repo = DepartmentRepository()
        self.ay_repo = AcademicYearRepository()
        self.audit_repo = AuditLogRepository()

    def _to_out(self, sec: Section) -> SectionOut:
        return SectionOut(
            id=sec.id,
            department_id=sec.department_id,
            department_code=sec.department.code,
            department_name=sec.department.name,
            academic_year_id=sec.academic_year_id,
            academic_year_name=sec.academic_year.name,
            semester_id=sec.semester_id,
            semester_number=sec.semester.number,
            semester_name=sec.semester.name,
            year_of_study=sec.year_of_study,
            name=sec.name,
            student_strength=sec.student_strength,
            max_capacity=sec.max_capacity,
            is_active=sec.is_active,
            created_at=sec.created_at,
            updated_at=sec.updated_at,
        )

    def _resolve_context(
        self,
        db: Session,
        *,
        department_id: uuid.UUID,
        academic_year_id: uuid.UUID | None = None,
        academic_year_name: str | None = None,
        semester_id: uuid.UUID | None = None,
        semester_number: int | None = None,
    ) -> tuple[uuid.UUID, uuid.UUID]:
        dept = self.dept_repo.get_by_id(db, department_id)
        if dept is None:
            raise NotFoundError("Department not found.")

        if academic_year_name is not None:
            ay = self.ay_repo.get_by_name(db, academic_year_name)
            if ay is None:
                raise NotFoundError(
                    f"Academic year '{academic_year_name}' was not found. Create it in Academic Years first."
                )
        elif academic_year_id is not None:
            ay = self.ay_repo.get_by_id(db, academic_year_id)
            if ay is None:
                raise NotFoundError("Academic year not found.")
        else:
            raise BadRequestError("Academic year is required.")

        if semester_number is not None:
            sem = self.ay_repo.get_semester_by_year_and_number(db, ay.id, semester_number)
            if sem is None:
                raise NotFoundError(
                    f"Semester {semester_number} was not found for academic year '{ay.name}'."
                )
        elif semester_id is not None:
            sem = self.ay_repo.get_semester_by_id(db, semester_id)
            if sem is None or sem.academic_year_id != ay.id:
                raise BadRequestError("Semester does not belong to the selected academic year.")
        else:
            raise BadRequestError("Semester is required.")

        return ay.id, sem.id

    def list_sections(
        self,
        db: Session,
        *,
        search: str | None = None,
        department_id: uuid.UUID | None = None,
        academic_year_id: uuid.UUID | None = None,
        semester_id: uuid.UUID | None = None,
        year_of_study: int | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> PaginatedResponse[SectionOut]:
        items, total = self.repo.list_paginated(
            db,
            search=search,
            department_id=department_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            year_of_study=year_of_study,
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

    def get_section(self, db: Session, section_id: uuid.UUID) -> SectionOut:
        sec = self.repo.get_by_id(db, section_id)
        if sec is None:
            raise NotFoundError("Section not found.")
        return self._to_out(sec)

    def create_section(
        self,
        db: Session,
        payload: SectionCreate,
        actor: User,
    ) -> SectionOut:
        resolved_ay_id, resolved_sem_id = self._resolve_context(
            db,
            department_id=payload.department_id,
            academic_year_id=payload.academic_year_id,
            academic_year_name=payload.academic_year_name,
            semester_id=payload.semester_id,
            semester_number=payload.semester_number,
        )
        existing = self.repo.get_by_context(
            db,
            department_id=payload.department_id,
            academic_year_id=resolved_ay_id,
            semester_id=resolved_sem_id,
            year_of_study=payload.year_of_study,
            name=payload.name,
        )
        if existing is not None:
            raise ConflictError(
                f"Section '{payload.name}' already exists for Year {payload.year_of_study} in this academic context."
            )

        sec = Section(
            department_id=payload.department_id,
            academic_year_id=resolved_ay_id,
            semester_id=resolved_sem_id,
            year_of_study=payload.year_of_study,
            name=payload.name,
            student_strength=payload.student_strength,
            max_capacity=payload.max_capacity,
            is_active=payload.is_active,
        )
        db.add(sec)
        db.flush()

        created = self.repo.get_by_id(db, sec.id)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SECTION_CREATED",
            entity_type="section",
            entity_id=str(sec.id),
            summary=(
                f"Created section {created.department.code} - Year {created.year_of_study} "  # type: ignore[union-attr]
                f"Section {created.name} ({created.student_strength}/{created.max_capacity})"
            ),
            details={"name": created.name, "year_of_study": created.year_of_study},  # type: ignore[union-attr]
        )
        db.commit()
        return self._to_out(created)  # type: ignore[arg-type]

    def update_section(
        self,
        db: Session,
        section_id: uuid.UUID,
        payload: SectionUpdate,
        actor: User,
    ) -> SectionOut:
        sec = self.repo.get_by_id(db, section_id)
        if sec is None:
            raise NotFoundError("Section not found.")

        updates = payload.model_dump(exclude_unset=True)
        next_dept = updates.get("department_id", sec.department_id)
        next_ay = updates.get("academic_year_id", sec.academic_year_id)
        next_ay_name = updates.get("academic_year_name")
        next_sem = updates.get("semester_id", sec.semester_id)
        next_sem_num = updates.get("semester_number")
        next_year = updates.get("year_of_study", sec.year_of_study)
        next_name = updates.get("name", sec.name)
        next_strength = updates.get("student_strength", sec.student_strength)
        next_capacity = updates.get("max_capacity", sec.max_capacity)

        if next_strength > next_capacity:
            raise BadRequestError("Student strength cannot exceed maximum capacity.")

        next_ay, next_sem = self._resolve_context(
            db,
            department_id=next_dept,
            academic_year_id=next_ay,
            academic_year_name=next_ay_name,
            semester_id=next_sem,
            semester_number=next_sem_num,
        )

        dup = self.repo.get_by_context(
            db,
            department_id=next_dept,
            academic_year_id=next_ay,
            semester_id=next_sem,
            year_of_study=next_year,
            name=next_name,
        )
        if dup is not None and dup.id != sec.id:
            raise ConflictError(
                f"Section '{next_name}' already exists for Year {next_year} in this academic context."
            )

        sec.department_id = next_dept
        sec.academic_year_id = next_ay
        sec.semester_id = next_sem
        sec.year_of_study = next_year
        sec.name = next_name
        sec.student_strength = next_strength
        sec.max_capacity = next_capacity
        if "is_active" in updates and updates["is_active"] is not None:
            sec.is_active = updates["is_active"]

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SECTION_UPDATED",
            entity_type="section",
            entity_id=str(sec.id),
            summary=f"Updated section {sec.department.code} - Year {sec.year_of_study} Section {sec.name}",
            details={"updated_fields": list(updates.keys())},
        )
        db.commit()
        return self.get_section(db, sec.id)

    def set_status(
        self,
        db: Session,
        section_id: uuid.UUID,
        is_active: bool,
        actor: User,
    ) -> SectionOut:
        sec = self.repo.get_by_id(db, section_id)
        if sec is None:
            raise NotFoundError("Section not found.")
        sec.is_active = is_active
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SECTION_RESTORED" if is_active else "SECTION_ARCHIVED",
            entity_type="section",
            entity_id=str(sec.id),
            summary=(
                f"{'Restored' if is_active else 'Archived'} section "
                f"{sec.department.code} Year {sec.year_of_study} - {sec.name}"
            ),
        )
        db.commit()
        return self.get_section(db, sec.id)

    def delete_section(
        self,
        db: Session,
        section_id: uuid.UUID,
        actor: User,
    ) -> None:
        sec = self.repo.get_by_id(db, section_id)
        if sec is None:
            raise NotFoundError("Section not found.")

        matching_students = int(
            db.scalar(
                select(func.count(Student.id)).where(
                    Student.department_id == sec.department_id,
                    Student.academic_year_id == sec.academic_year_id,
                    Student.semester_id == sec.semester_id,
                    Student.current_year == sec.year_of_study,
                    func.upper(Student.section) == sec.name.upper(),
                )
            )
            or 0
        )
        tt_sessions = int(
            db.scalar(
                select(func.count(TimetableSessionSection.id)).where(
                    TimetableSessionSection.section_id == section_id
                )
            )
            or 0
        )
        reports = int(
            db.scalar(
                select(func.count(ClassIssueReport.id)).where(
                    ClassIssueReport.section_id == section_id
                )
            )
            or 0
        )
        incidents = int(
            db.scalar(
                select(func.count(SessionIncident.id)).where(
                    SessionIncident.section_id == section_id
                )
            )
            or 0
        )

        reasons: list[str] = []
        if matching_students > 0:
            reasons.append(f"{matching_students} enrolled student(s)")
        if tt_sessions > 0:
            reasons.append(f"{tt_sessions} timetable session(s)")
        if reports > 0 or incidents > 0:
            reasons.append(f"{reports + incidents} class report/incident record(s)")
        if reasons:
            raise ConflictError(
                f"Cannot delete section '{sec.name}' because {', '.join(reasons)} are associated with it. "
                "Archive the section instead."
            )

        label = f"{sec.department.code} Year {sec.year_of_study} - {sec.name}"
        db.delete(sec)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SECTION_DELETED",
            entity_type="section",
            entity_id=str(section_id),
            summary=f"Deleted section {label}",
        )
        db.commit()
