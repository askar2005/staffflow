import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.academic_year import Semester
from app.models.user import User
from app.repositories.academic_year_repo import AcademicYearRepository
from app.repositories.audit_log_repo import AuditLogRepository
from app.schemas.academic_year import (
    AcademicYearCreate,
    AcademicYearOut,
    AcademicYearUpdate,
    SemesterCreate,
    SemesterOut,
    SemesterUpdate,
)
from app.schemas.common import PaginatedResponse


class AcademicYearService:
    def __init__(self) -> None:
        self.repo = AcademicYearRepository()
        self.audit_repo = AuditLogRepository()

    def _to_semester_out(self, sem: Semester) -> SemesterOut:
        return SemesterOut(
            id=sem.id,
            academic_year_id=sem.academic_year_id,
            academic_year_name=sem.academic_year.name if sem.academic_year else None,
            number=sem.number,
            name=sem.name,
            start_date=sem.start_date,
            end_date=sem.end_date,
            is_active=sem.is_active,
            is_current=sem.is_current,
            created_at=sem.created_at,
            updated_at=sem.updated_at,
        )

    def list_academic_years(
        self,
        db: Session,
        *,
        search: str | None = None,
        is_active: bool | None = None,
    ) -> list[AcademicYearOut]:
        years = self.repo.list_all(db, search=search, is_active=is_active)
        return [AcademicYearOut.model_validate(item) for item in years]

    def get_academic_year(self, db: Session, year_id: uuid.UUID) -> AcademicYearOut:
        year = self.repo.get_by_id(db, year_id)
        if year is None:
            raise NotFoundError("Academic year not found.")
        return AcademicYearOut.model_validate(year)

    def create_academic_year(
        self,
        db: Session,
        payload: AcademicYearCreate,
        actor: User,
    ) -> AcademicYearOut:
        if self.repo.get_by_name(db, payload.name) is not None:
            raise ConflictError(f"Academic year '{payload.name}' already exists.")

        overlapping = self.repo.find_overlapping(db, payload.start_date, payload.end_date)
        if overlapping is not None:
            raise ConflictError(
                f"Date range overlaps with existing academic year '{overlapping.name}' "
                f"({overlapping.start_date} to {overlapping.end_date})."
            )

        if payload.is_current:
            self.repo.clear_current_year(db)
        if payload.is_active:
            self.repo.deactivate_all(db)

        year = self.repo.create_with_semesters(
            db,
            name=payload.name,
            start_date=payload.start_date,
            end_date=payload.end_date,
            is_active=payload.is_active or payload.is_current,
            is_current=payload.is_current,
            semester_count=payload.semester_count,
        )
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="ACADEMIC_YEAR_CREATED",
            entity_type="academic_year",
            entity_id=str(year.id),
            summary=f"Created academic year {year.name} with {payload.semester_count} semesters",
            details={
                "name": year.name,
                "is_active": year.is_active,
                "is_current": year.is_current,
            },
        )
        db.commit()
        created = self.repo.get_by_id(db, year.id)
        return AcademicYearOut.model_validate(created)

    def update_academic_year(
        self,
        db: Session,
        year_id: uuid.UUID,
        payload: AcademicYearUpdate,
        actor: User,
    ) -> AcademicYearOut:
        year = self.repo.get_by_id(db, year_id)
        if year is None:
            raise NotFoundError("Academic year not found.")

        updates = payload.model_dump(exclude_unset=True)
        next_name = updates.get("name", year.name).strip()
        next_start = updates.get("start_date", year.start_date)
        next_end = updates.get("end_date", year.end_date)

        if next_end <= next_start:
            raise BadRequestError("End date must be after start date.")

        existing_name = self.repo.get_by_name(db, next_name)
        if existing_name is not None and existing_name.id != year.id:
            raise ConflictError(f"Academic year '{next_name}' already exists.")

        overlapping = self.repo.find_overlapping(db, next_start, next_end, exclude_id=year.id)
        if overlapping is not None:
            raise ConflictError(
                f"Date range overlaps with existing academic year '{overlapping.name}'."
            )

        if updates.get("is_current") is True:
            self.repo.clear_current_year(db)
            year.is_current = True
            year.is_active = True
        elif "is_current" in updates and updates["is_current"] is False:
            year.is_current = False

        if "is_active" in updates and updates["is_active"] is not None:
            year.is_active = updates["is_active"]
            if not year.is_active:
                year.is_current = False

        year.name = next_name
        year.start_date = next_start
        year.end_date = next_end

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="ACADEMIC_YEAR_UPDATED",
            entity_type="academic_year",
            entity_id=str(year.id),
            summary=f"Updated academic year {year.name}",
            details={"updated_fields": list(updates.keys())},
        )
        db.commit()
        updated = self.repo.get_by_id(db, year.id)
        return AcademicYearOut.model_validate(updated)

    def activate_academic_year(
        self,
        db: Session,
        year_id: uuid.UUID,
        actor: User,
        mark_current: bool = True,
    ) -> AcademicYearOut:
        year = self.repo.get_by_id(db, year_id)
        if year is None:
            raise NotFoundError("Academic year not found.")

        self.repo.deactivate_all(db)
        year.is_active = True
        if mark_current:
            self.repo.clear_current_year(db)
            year.is_current = True

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="ACADEMIC_YEAR_ACTIVATED",
            entity_type="academic_year",
            entity_id=str(year.id),
            summary=f"Activated academic year {year.name}"
            + (" (marked current)" if mark_current else ""),
            details={"name": year.name, "is_current": year.is_current},
        )
        db.commit()
        updated = self.repo.get_by_id(db, year_id)
        return AcademicYearOut.model_validate(updated)

    def delete_academic_year(
        self,
        db: Session,
        year_id: uuid.UUID,
        actor: User,
    ) -> None:
        year = self.repo.get_by_id(db, year_id)
        if year is None:
            raise NotFoundError("Academic year not found.")

        deps = self.repo.count_academic_year_dependencies(db, year_id)
        blocking = {k: v for k, v in deps.items() if v > 0}
        if blocking:
            summary_parts = ", ".join(f"{v} {k}" for k, v in blocking.items())
            raise ConflictError(
                f"Cannot delete academic year '{year.name}' because dependent records exist: {summary_parts}."
            )

        name = year.name
        db.delete(year)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="ACADEMIC_YEAR_DELETED",
            entity_type="academic_year",
            entity_id=str(year_id),
            summary=f"Deleted academic year {name}",
            details={"name": name},
        )
        db.commit()

    # Semester Management
    def list_semesters(
        self,
        db: Session,
        *,
        academic_year_id: uuid.UUID | None = None,
        search: str | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[SemesterOut]:
        items, total = self.repo.list_semesters(
            db,
            academic_year_id=academic_year_id,
            search=search,
            is_active=is_active,
            page=page,
            page_size=page_size,
        )
        return PaginatedResponse.create(
            items=[self._to_semester_out(s) for s in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_semester(self, db: Session, semester_id: uuid.UUID) -> SemesterOut:
        sem = self.repo.get_semester_by_id(db, semester_id)
        if sem is None:
            raise NotFoundError("Semester not found.")
        return self._to_semester_out(sem)

    def create_semester(
        self,
        db: Session,
        payload: SemesterCreate,
        actor: User,
    ) -> SemesterOut:
        ay = self.repo.get_by_id(db, payload.academic_year_id)
        if ay is None:
            raise NotFoundError("Academic year not found.")

        if self.repo.get_semester_by_year_and_number(db, ay.id, payload.number) is not None:
            raise ConflictError(
                f"Semester {payload.number} already exists in academic year '{ay.name}'."
            )

        if payload.start_date and payload.end_date:
            if payload.start_date < ay.start_date or payload.end_date > ay.end_date:
                raise BadRequestError(
                    f"Semester dates must fall within academic year '{ay.name}' "
                    f"({ay.start_date} to {ay.end_date})."
                )
            overlap = self.repo.find_overlapping_semester(
                db, ay.id, payload.start_date, payload.end_date
            )
            if overlap is not None:
                raise ConflictError(
                    f"Semester dates overlap with '{overlap.name}' "
                    f"({overlap.start_date} to {overlap.end_date})."
                )

        if payload.is_current:
            self.repo.clear_current_semester(db, ay.id)

        sem = Semester(
            academic_year_id=ay.id,
            number=payload.number,
            name=payload.name.strip(),
            start_date=payload.start_date,
            end_date=payload.end_date,
            is_active=payload.is_active or payload.is_current,
            is_current=payload.is_current,
        )
        db.add(sem)
        db.flush()

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SEMESTER_CREATED",
            entity_type="semester",
            entity_id=str(sem.id),
            summary=f"Created {sem.name} (Sem {sem.number}) under {ay.name}",
            details={"academic_year": ay.name, "number": sem.number},
        )
        db.commit()
        return self.get_semester(db, sem.id)

    def update_semester(
        self,
        db: Session,
        semester_id: uuid.UUID,
        payload: SemesterUpdate,
        actor: User,
    ) -> SemesterOut:
        sem = self.repo.get_semester_by_id(db, semester_id)
        if sem is None:
            raise NotFoundError("Semester not found.")
        ay = sem.academic_year

        updates = payload.model_dump(exclude_unset=True)
        next_num = updates.get("number", sem.number)
        if next_num != sem.number:
            dup = self.repo.get_semester_by_year_and_number(db, ay.id, next_num)
            if dup is not None and dup.id != sem.id:
                raise ConflictError(
                    f"Semester {next_num} already exists in academic year '{ay.name}'."
                )
            sem.number = next_num

        if "name" in updates and updates["name"] is not None:
            sem.name = updates["name"].strip()

        next_start = updates.get("start_date", sem.start_date)
        next_end = updates.get("end_date", sem.end_date)
        if (next_start is None) != (next_end is None):
            raise BadRequestError("Provide both start_date and end_date, or leave both empty.")
        if next_start and next_end:
            if next_end <= next_start:
                raise BadRequestError("Semester end date must be after start date.")
            if next_start < ay.start_date or next_end > ay.end_date:
                raise BadRequestError(
                    f"Semester dates must fall within academic year '{ay.name}' "
                    f"({ay.start_date} to {ay.end_date})."
                )
            overlap = self.repo.find_overlapping_semester(
                db, ay.id, next_start, next_end, exclude_id=sem.id
            )
            if overlap is not None:
                raise ConflictError(
                    f"Semester dates overlap with '{overlap.name}' "
                    f"({overlap.start_date} to {overlap.end_date})."
                )
            sem.start_date = next_start
            sem.end_date = next_end

        if updates.get("is_current") is True:
            self.repo.clear_current_semester(db, ay.id)
            sem.is_current = True
            sem.is_active = True
        elif "is_current" in updates and updates["is_current"] is False:
            sem.is_current = False

        if "is_active" in updates and updates["is_active"] is not None:
            sem.is_active = updates["is_active"]
            if not sem.is_active:
                sem.is_current = False

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SEMESTER_UPDATED",
            entity_type="semester",
            entity_id=str(sem.id),
            summary=f"Updated {sem.name} under {ay.name}",
            details={"updated_fields": list(updates.keys())},
        )
        db.commit()
        return self.get_semester(db, sem.id)

    def delete_semester(
        self,
        db: Session,
        semester_id: uuid.UUID,
        actor: User,
    ) -> None:
        sem = self.repo.get_semester_by_id(db, semester_id)
        if sem is None:
            raise NotFoundError("Semester not found.")

        deps = self.repo.count_semester_dependencies(db, semester_id)
        blocking = {k: v for k, v in deps.items() if v > 0}
        if blocking:
            summary_parts = ", ".join(f"{v} {k}" for k, v in blocking.items())
            raise ConflictError(
                f"Cannot delete '{sem.name}' because dependent records exist: {summary_parts}."
            )

        label = f"{sem.name} ({sem.academic_year.name})"
        db.delete(sem)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="SEMESTER_DELETED",
            entity_type="semester",
            entity_id=str(semester_id),
            summary=f"Deleted semester {label}",
        )
        db.commit()
