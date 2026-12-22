import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.subject import Subject, SubjectType


class SubjectRepository:
    def get_by_id(self, db: Session, subject_id: uuid.UUID) -> Subject | None:
        stmt = (
            select(Subject)
            .where(Subject.id == subject_id)
            .options(
                joinedload(Subject.department),
                joinedload(Subject.academic_year),
                joinedload(Subject.semester),
                joinedload(Subject.lab_configuration),
            )
        )
        return db.scalar(stmt)

    def get_by_context_code(
        self,
        db: Session,
        *,
        department_id: uuid.UUID,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID,
        code: str,
    ) -> Subject | None:
        stmt = select(Subject).where(
            Subject.department_id == department_id,
            Subject.academic_year_id == academic_year_id,
            Subject.semester_id == semester_id,
            func.upper(Subject.code) == code.strip().upper(),
        )
        return db.scalar(stmt)

    def list_paginated(
        self,
        db: Session,
        *,
        search: str | None = None,
        department_id: uuid.UUID | None = None,
        academic_year_id: uuid.UUID | None = None,
        semester_id: uuid.UUID | None = None,
        year_of_study: int | None = None,
        subject_type: SubjectType | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> tuple[list[Subject], int]:
        filters = []
        if search and search.strip():
            term = f"%{search.strip()}%"
            filters.append(or_(Subject.code.ilike(term), Subject.name.ilike(term)))
        if department_id is not None:
            filters.append(Subject.department_id == department_id)
        if academic_year_id is not None:
            filters.append(Subject.academic_year_id == academic_year_id)
        if semester_id is not None:
            filters.append(Subject.semester_id == semester_id)
        if year_of_study is not None:
            filters.append(Subject.year_of_study == year_of_study)
        if subject_type is not None:
            filters.append(Subject.subject_type == subject_type)
        if is_active is not None:
            filters.append(Subject.is_active.is_(is_active))

        total_stmt = select(func.count(Subject.id))
        if filters:
            total_stmt = total_stmt.where(*filters)
        total = int(db.scalar(total_stmt) or 0)

        stmt = (
            select(Subject)
            .options(
                joinedload(Subject.department),
                joinedload(Subject.academic_year),
                joinedload(Subject.semester),
                joinedload(Subject.lab_configuration),
            )
            .where(*filters)
            .order_by(Subject.code.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(db.scalars(stmt).all()), total
