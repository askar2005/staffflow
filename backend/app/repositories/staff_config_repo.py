import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.staff import (
    Staff,
    StaffQualification,
    StaffSubjectEligibility,
    StaffWorkloadConfiguration,
)
from app.models.subject import Subject


class StaffConfigRepository:
    def list_qualifications(self, db: Session, staff_pk: uuid.UUID) -> list[StaffQualification]:
        stmt = (
            select(StaffQualification)
            .where(StaffQualification.staff_id == staff_pk)
            .order_by(StaffQualification.is_primary.desc(), StaffQualification.created_at.asc())
        )
        return list(db.scalars(stmt).all())

    def get_qualification(
        self, db: Session, staff_pk: uuid.UUID, qualification_id: uuid.UUID
    ) -> StaffQualification | None:
        stmt = select(StaffQualification).where(
            StaffQualification.id == qualification_id,
            StaffQualification.staff_id == staff_pk,
        )
        return db.scalar(stmt)

    def get_eligibility_by_id(
        self, db: Session, eligibility_id: uuid.UUID
    ) -> StaffSubjectEligibility | None:
        stmt = (
            select(StaffSubjectEligibility)
            .where(StaffSubjectEligibility.id == eligibility_id)
            .options(
                joinedload(StaffSubjectEligibility.staff).joinedload(Staff.department),
                joinedload(StaffSubjectEligibility.subject).joinedload(Subject.department),
                joinedload(StaffSubjectEligibility.subject).joinedload(Subject.semester),
                joinedload(StaffSubjectEligibility.verified_by_user),
            )
        )
        return db.scalar(stmt)

    def get_eligibility_by_pair(
        self, db: Session, staff_pk: uuid.UUID, subject_id: uuid.UUID
    ) -> StaffSubjectEligibility | None:
        stmt = select(StaffSubjectEligibility).where(
            StaffSubjectEligibility.staff_id == staff_pk,
            StaffSubjectEligibility.subject_id == subject_id,
        )
        return db.scalar(stmt)

    def list_eligibilities(
        self,
        db: Session,
        *,
        search: str | None = None,
        staff_id: uuid.UUID | None = None,
        subject_id: uuid.UUID | None = None,
        department_id: uuid.UUID | None = None,
        hod_verified: bool | None = None,
        eligibility_status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[StaffSubjectEligibility], int]:
        stmt = (
            select(StaffSubjectEligibility)
            .join(Staff, StaffSubjectEligibility.staff_id == Staff.id)
            .outerjoin(Subject, StaffSubjectEligibility.subject_id == Subject.id)
        )
        count_stmt = (
            select(func.count(StaffSubjectEligibility.id))
            .join(Staff, StaffSubjectEligibility.staff_id == Staff.id)
            .outerjoin(Subject, StaffSubjectEligibility.subject_id == Subject.id)
        )

        filters = []
        if search and search.strip():
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Staff.full_name.ilike(term),
                    Staff.staff_id.ilike(term),
                    StaffSubjectEligibility.subject_code.ilike(term),
                    StaffSubjectEligibility.subject_name.ilike(term),
                )
            )
        if staff_id is not None:
            filters.append(StaffSubjectEligibility.staff_id == staff_id)
        if subject_id is not None:
            filters.append(StaffSubjectEligibility.subject_id == subject_id)
        if department_id is not None:
            filters.append(Staff.department_id == department_id)
        if hod_verified is not None:
            filters.append(StaffSubjectEligibility.hod_verified.is_(hod_verified))
        if eligibility_status and eligibility_status.strip():
            filters.append(
                StaffSubjectEligibility.eligibility_status == eligibility_status.strip().upper()
            )

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int(db.scalar(count_stmt) or 0)
        stmt = (
            stmt.options(
                joinedload(StaffSubjectEligibility.staff).joinedload(Staff.department),
                joinedload(StaffSubjectEligibility.subject).joinedload(Subject.department),
                joinedload(StaffSubjectEligibility.subject).joinedload(Subject.semester),
                joinedload(StaffSubjectEligibility.verified_by_user),
            )
            .order_by(StaffSubjectEligibility.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(db.scalars(stmt).all()), total

    def get_workload_config(
        self, db: Session, staff_pk: uuid.UUID
    ) -> StaffWorkloadConfiguration | None:
        stmt = select(StaffWorkloadConfiguration).where(
            StaffWorkloadConfiguration.staff_id == staff_pk
        )
        return db.scalar(stmt)
