import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.staff import EmploymentStatus, Staff, StaffQualification


class StaffRepository:
    def get_by_id(self, db: Session, staff_pk: uuid.UUID) -> Staff | None:
        stmt = (
            select(Staff)
            .where(Staff.id == staff_pk)
            .options(
                joinedload(Staff.department),
                joinedload(Staff.user),
                selectinload(Staff.qualifications),
                selectinload(Staff.subject_eligibilities),
            )
        )
        return db.scalar(stmt)

    def get_by_staff_id(self, db: Session, staff_id: str) -> Staff | None:
        stmt = select(Staff).where(func.upper(Staff.staff_id) == staff_id.strip().upper())
        return db.scalar(stmt)

    def get_by_email(self, db: Session, email: str) -> Staff | None:
        stmt = select(Staff).where(func.lower(Staff.email) == email.strip().lower())
        return db.scalar(stmt)

    def list_paginated(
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
    ) -> tuple[list[Staff], int]:
        filters = []
        if search and search.strip():
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Staff.staff_id.ilike(term),
                    Staff.full_name.ilike(term),
                    Staff.email.ilike(term),
                    Staff.designation.ilike(term),
                )
            )
        if department_id is not None:
            filters.append(Staff.department_id == department_id)
        if employment_status is not None:
            filters.append(Staff.employment_status == employment_status)
        if qualification and qualification.strip():
            qterm = f"%{qualification.strip()}%"
            filters.append(
                Staff.qualifications.any(
                    or_(
                        StaffQualification.qualification.ilike(qterm),
                        StaffQualification.degree.ilike(qterm),
                        StaffQualification.specialization.ilike(qterm),
                    )
                )
            )
        if is_active is not None:
            filters.append(Staff.is_active.is_(is_active))

        total_stmt = select(func.count(Staff.id))
        if filters:
            total_stmt = total_stmt.where(*filters)
        total = int(db.scalar(total_stmt) or 0)

        stmt = (
            select(Staff)
            .options(
                joinedload(Staff.department),
                selectinload(Staff.qualifications),
                selectinload(Staff.subject_eligibilities),
            )
            .where(*filters)
            .order_by(Staff.full_name.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(db.scalars(stmt).all())
        return items, total
