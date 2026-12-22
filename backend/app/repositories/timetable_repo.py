import uuid

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.models.room import Room
from app.models.schedule_config import WorkingDay
from app.models.section import Section
from app.models.staff import Staff
from app.models.subject import Subject
from app.models.timetable import (
    Timetable,
    TimetableGenerationJob,
    TimetableSession,
    TimetableSessionSection,
    TimetableStatus,
    TimetableVersion,
)


class TimetableRepository:
    def get_by_id(self, db: Session, timetable_id: uuid.UUID) -> Timetable | None:
        stmt = (
            select(Timetable)
            .where(Timetable.id == timetable_id)
            .options(
                selectinload(Timetable.academic_year),
                selectinload(Timetable.semester),
                selectinload(Timetable.sessions)
                .selectinload(TimetableSession.subject),
                selectinload(Timetable.sessions)
                .selectinload(TimetableSession.staff),
                selectinload(Timetable.sessions)
                .selectinload(TimetableSession.room),
                selectinload(Timetable.sessions)
                .selectinload(TimetableSession.section_links)
                .selectinload(TimetableSessionSection.section)
                .selectinload(Section.department),
            )
            .execution_options(populate_existing=True)
        )
        return db.scalar(stmt)

    def list_timetables(
        self,
        db: Session,
        *,
        academic_year_id: uuid.UUID | None = None,
        semester_id: uuid.UUID | None = None,
        status: TimetableStatus | None = None,
    ) -> list[Timetable]:
        stmt = (
            select(Timetable)
            .options(
                selectinload(Timetable.academic_year),
                selectinload(Timetable.semester),
            )
            .order_by(desc(Timetable.created_at))
        )
        if academic_year_id is not None:
            stmt = stmt.where(Timetable.academic_year_id == academic_year_id)
        if semester_id is not None:
            stmt = stmt.where(Timetable.semester_id == semester_id)
        if status is not None:
            stmt = stmt.where(Timetable.status == status)
        return list(db.scalars(stmt).all())

    def get_latest_published(
        self,
        db: Session,
        *,
        academic_year_id: uuid.UUID | None = None,
        semester_id: uuid.UUID | None = None,
    ) -> Timetable | None:
        stmt = (
            select(Timetable)
            .where(Timetable.status == TimetableStatus.PUBLISHED)
            .options(
                selectinload(Timetable.academic_year),
                selectinload(Timetable.semester),
                selectinload(Timetable.sessions)
                .selectinload(TimetableSession.subject),
                selectinload(Timetable.sessions)
                .selectinload(TimetableSession.staff),
                selectinload(Timetable.sessions)
                .selectinload(TimetableSession.room),
                selectinload(Timetable.sessions)
                .selectinload(TimetableSession.section_links)
                .selectinload(TimetableSessionSection.section)
                .selectinload(Section.department),
            )
            .order_by(desc(Timetable.published_at), desc(Timetable.created_at))
        )
        if academic_year_id is not None:
            stmt = stmt.where(Timetable.academic_year_id == academic_year_id)
        if semester_id is not None:
            stmt = stmt.where(Timetable.semester_id == semester_id)
        return db.scalars(stmt).first()

    def get_session_by_id(self, db: Session, session_id: uuid.UUID) -> TimetableSession | None:
        stmt = (
            select(TimetableSession)
            .where(TimetableSession.id == session_id)
            .options(
                selectinload(TimetableSession.subject),
                selectinload(TimetableSession.staff),
                selectinload(TimetableSession.room),
                selectinload(TimetableSession.section_links)
                .selectinload(TimetableSessionSection.section)
                .selectinload(Section.department),
            )
        )
        return db.scalar(stmt)

    def list_versions(self, db: Session, timetable_id: uuid.UUID) -> list[TimetableVersion]:
        stmt = (
            select(TimetableVersion)
            .where(TimetableVersion.timetable_id == timetable_id)
            .order_by(desc(TimetableVersion.version_number))
        )
        return list(db.scalars(stmt).all())

    def get_version_by_id(self, db: Session, version_id: uuid.UUID) -> TimetableVersion | None:
        stmt = select(TimetableVersion).where(TimetableVersion.id == version_id)
        return db.scalar(stmt)

    def get_generation_job(self, db: Session, job_id: uuid.UUID) -> TimetableGenerationJob | None:
        stmt = select(TimetableGenerationJob).where(TimetableGenerationJob.id == job_id)
        return db.scalar(stmt)

    def list_generation_jobs(self, db: Session, limit: int = 10) -> list[TimetableGenerationJob]:
        stmt = (
            select(TimetableGenerationJob)
            .order_by(desc(TimetableGenerationJob.created_at))
            .limit(limit)
        )
        return list(db.scalars(stmt).all())

    def load_working_days(
        self,
        db: Session,
        *,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID,
    ) -> list[WorkingDay]:
        sem_stmt = (
            select(WorkingDay)
            .where(
                WorkingDay.academic_year_id == academic_year_id,
                WorkingDay.semester_id == semester_id,
            )
            .options(selectinload(WorkingDay.periods), selectinload(WorkingDay.breaks))
            .order_by(WorkingDay.day_of_week.asc())
        )
        sem_days = list(db.scalars(sem_stmt).all())
        if sem_days:
            return sem_days

        ay_stmt = (
            select(WorkingDay)
            .where(
                WorkingDay.academic_year_id == academic_year_id,
                WorkingDay.semester_id.is_(None),
            )
            .options(selectinload(WorkingDay.periods), selectinload(WorkingDay.breaks))
            .order_by(WorkingDay.day_of_week.asc())
        )
        return list(db.scalars(ay_stmt).all())

    def load_sections_by_ids(
        self,
        db: Session,
        section_ids: list[uuid.UUID],
    ) -> list[Section]:
        if not section_ids:
            return []
        stmt = (
            select(Section)
            .where(Section.id.in_(section_ids), Section.is_active.is_(True))
            .options(selectinload(Section.department))
            .order_by(Section.year_of_study.asc(), Section.name.asc())
        )
        return list(db.scalars(stmt).all())

    def load_subjects_for_context(
        self,
        db: Session,
        *,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID,
        department_ids: list[uuid.UUID],
        years_of_study: list[int],
    ) -> list[Subject]:
        if not department_ids or not years_of_study:
            return []
        stmt = (
            select(Subject)
            .where(
                Subject.academic_year_id == academic_year_id,
                Subject.semester_id == semester_id,
                Subject.department_id.in_(department_ids),
                Subject.year_of_study.in_(years_of_study),
                Subject.is_active.is_(True),
            )
            .options(selectinload(Subject.lab_configuration))
            .order_by(Subject.year_of_study.asc(), Subject.code.asc())
        )
        return list(db.scalars(stmt).all())

    def load_active_staff(self, db: Session) -> list[Staff]:
        stmt = (
            select(Staff)
            .where(Staff.is_active.is_(True))
            .options(
                selectinload(Staff.department),
                selectinload(Staff.workload_config),
                selectinload(Staff.subject_eligibilities),
            )
            .execution_options(populate_existing=True)
            .order_by(Staff.full_name.asc())
        )
        return list(db.scalars(stmt).all())

    def load_active_rooms(self, db: Session) -> list[Room]:
        stmt = (
            select(Room)
            .where(Room.is_active.is_(True))
            .options(selectinload(Room.laboratory_details))
            .execution_options(populate_existing=True)
            .order_by(Room.code.asc())
        )
        return list(db.scalars(stmt).all())
