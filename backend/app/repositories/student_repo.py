import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.student import Student


class StudentRepository:
    def get_by_id(self, db: Session, student_pk: uuid.UUID) -> Student | None:
        stmt = (
            select(Student)
            .where(Student.id == student_pk)
            .options(
                joinedload(Student.user),
                joinedload(Student.department),
                joinedload(Student.academic_year),
                joinedload(Student.semester),
            )
        )
        return db.scalar(stmt)

    def get_by_register_number(self, db: Session, register_number: str) -> Student | None:
        stmt = select(Student).where(
            func.upper(Student.register_number) == register_number.strip().upper()
        )
        return db.scalar(stmt)

    def get_by_email(self, db: Session, email: str) -> Student | None:
        stmt = select(Student).where(func.lower(Student.email) == email.strip().lower())
        return db.scalar(stmt)

    def existing_register_numbers(self, db: Session, register_numbers: set[str]) -> set[str]:
        if not register_numbers:
            return set()
        stmt = select(Student.register_number).where(
            func.upper(Student.register_number).in_(register_numbers)
        )
        return {val.upper() for val in db.scalars(stmt).all()}

    def list_paginated(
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
    ) -> tuple[list[Student], int]:
        filters = []
        if search and search.strip():
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Student.register_number.ilike(term),
                    Student.full_name.ilike(term),
                    Student.email.ilike(term),
                )
            )
        if department_id is not None:
            filters.append(Student.department_id == department_id)
        if academic_year_id is not None:
            filters.append(Student.academic_year_id == academic_year_id)
        if semester_id is not None:
            filters.append(Student.semester_id == semester_id)
        if current_year is not None:
            filters.append(Student.current_year == current_year)
        if section and section.strip():
            filters.append(func.upper(Student.section) == section.strip().upper())
        if batch_academic_year and batch_academic_year.strip():
            filters.append(Student.batch_academic_year == batch_academic_year.strip())
        if is_active is not None:
            filters.append(Student.is_active.is_(is_active))

        total_stmt = select(func.count(Student.id))
        if filters:
            total_stmt = total_stmt.where(*filters)
        total = int(db.scalar(total_stmt) or 0)

        stmt = (
            select(Student)
            .options(
                joinedload(Student.department),
                joinedload(Student.academic_year),
                joinedload(Student.semester),
            )
            .where(*filters)
            .order_by(Student.register_number.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(db.scalars(stmt).all())
        return items, total
