import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.section import Section


class SectionRepository:
    def get_by_id(self, db: Session, section_id: uuid.UUID) -> Section | None:
        stmt = (
            select(Section)
            .where(Section.id == section_id)
            .options(
                joinedload(Section.department),
                joinedload(Section.academic_year),
                joinedload(Section.semester),
            )
        )
        return db.scalar(stmt)

    def get_by_context(
        self,
        db: Session,
        *,
        department_id: uuid.UUID,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID,
        year_of_study: int,
        name: str,
    ) -> Section | None:
        stmt = select(Section).where(
            Section.department_id == department_id,
            Section.academic_year_id == academic_year_id,
            Section.semester_id == semester_id,
            Section.year_of_study == year_of_study,
            func.upper(Section.name) == name.strip().upper(),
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
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> tuple[list[Section], int]:
        filters = []
        if search and search.strip():
            filters.append(Section.name.ilike(f"%{search.strip()}%"))
        if department_id is not None:
            filters.append(Section.department_id == department_id)
        if academic_year_id is not None:
            filters.append(Section.academic_year_id == academic_year_id)
        if semester_id is not None:
            filters.append(Section.semester_id == semester_id)
        if year_of_study is not None:
            filters.append(Section.year_of_study == year_of_study)
        if is_active is not None:
            filters.append(Section.is_active.is_(is_active))

        total_stmt = select(func.count(Section.id))
        if filters:
            total_stmt = total_stmt.where(*filters)
        total = int(db.scalar(total_stmt) or 0)

        stmt = (
            select(Section)
            .options(
                joinedload(Section.department),
                joinedload(Section.academic_year),
                joinedload(Section.semester),
            )
            .where(*filters)
            .order_by(Section.year_of_study.asc(), Section.name.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(db.scalars(stmt).all()), total
