import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.department import Department
from app.models.staff import Staff
from app.models.student import Student


class DepartmentRepository:
    def get_by_id(self, db: Session, department_id: uuid.UUID) -> Department | None:
        stmt = (
            select(Department)
            .where(Department.id == department_id)
            .options(joinedload(Department.hod_user))
        )
        return db.scalar(stmt)

    def get_by_code(self, db: Session, code: str) -> Department | None:
        stmt = select(Department).where(func.upper(Department.code) == code.strip().upper())
        return db.scalar(stmt)

    def get_by_name(self, db: Session, name: str) -> Department | None:
        stmt = select(Department).where(func.lower(Department.name) == name.strip().lower())
        return db.scalar(stmt)

    def list_paginated(
        self,
        db: Session,
        *,
        search: str | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> tuple[list[Department], int, dict[uuid.UUID, int], dict[uuid.UUID, int]]:
        filters = []
        if search and search.strip():
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Department.code.ilike(term),
                    Department.name.ilike(term),
                )
            )
        if is_active is not None:
            filters.append(Department.is_active.is_(is_active))

        total_stmt = select(func.count(Department.id))
        if filters:
            total_stmt = total_stmt.where(*filters)
        total = int(db.scalar(total_stmt) or 0)

        stmt = (
            select(Department)
            .options(joinedload(Department.hod_user))
            .where(*filters)
            .order_by(Department.name.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(db.scalars(stmt).all())

        dept_ids = [item.id for item in items]
        faculty_counts: dict[uuid.UUID, int] = {}
        student_counts: dict[uuid.UUID, int] = {}
        if dept_ids:
            faculty_counts = {
                dept_id: int(count)
                for dept_id, count in db.execute(
                    select(Staff.department_id, func.count(Staff.id))
                    .where(Staff.department_id.in_(dept_ids))
                    .group_by(Staff.department_id)
                ).all()
            }
            student_counts = {
                dept_id: int(count)
                for dept_id, count in db.execute(
                    select(Student.department_id, func.count(Student.id))
                    .where(Student.department_id.in_(dept_ids))
                    .group_by(Student.department_id)
                ).all()
            }

        return items, total, faculty_counts, student_counts

    def count_dependencies(self, db: Session, department_id: uuid.UUID) -> tuple[int, int]:
        faculty_count = int(
            db.scalar(
                select(func.count(Staff.id)).where(Staff.department_id == department_id)
            )
            or 0
        )
        student_count = int(
            db.scalar(
                select(func.count(Student.id)).where(Student.department_id == department_id)
            )
            or 0
        )
        return faculty_count, student_count
