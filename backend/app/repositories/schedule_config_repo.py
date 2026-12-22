import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.schedule_config import WorkingDay


class ScheduleConfigRepository:
    def list_working_days(
        self,
        db: Session,
        *,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID | None = None,
    ) -> list[WorkingDay]:
        stmt = (
            select(WorkingDay)
            .where(WorkingDay.academic_year_id == academic_year_id)
            .options(
                selectinload(WorkingDay.periods),
                selectinload(WorkingDay.breaks),
            )
            .order_by(WorkingDay.day_of_week.asc())
        )
        if semester_id is None:
            stmt = stmt.where(WorkingDay.semester_id.is_(None))
        else:
            stmt = stmt.where(WorkingDay.semester_id == semester_id)
        return list(db.scalars(stmt).all())

    def delete_scope(
        self,
        db: Session,
        *,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID | None = None,
    ) -> None:
        days = self.list_working_days(
            db, academic_year_id=academic_year_id, semester_id=semester_id
        )
        for day in days:
            db.delete(day)
        db.flush()
