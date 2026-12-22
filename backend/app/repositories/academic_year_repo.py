import uuid
from datetime import date

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.academic_year import AcademicYear, Semester
from app.models.schedule_config import BreakConfiguration, PeriodConfiguration, WorkingDay
from app.models.section import Section
from app.models.staff import StaffWorkloadConfiguration
from app.models.student import Student
from app.models.subject import Subject
from app.models.timetable import Timetable


class AcademicYearRepository:
    def list_all(
        self,
        db: Session,
        *,
        search: str | None = None,
        is_active: bool | None = None,
    ) -> list[AcademicYear]:
        stmt = (
            select(AcademicYear)
            .options(selectinload(AcademicYear.semesters))
            .order_by(AcademicYear.start_date.desc())
        )
        if search and search.strip():
            stmt = stmt.where(AcademicYear.name.ilike(f"%{search.strip()}%"))
        if is_active is not None:
            stmt = stmt.where(AcademicYear.is_active.is_(is_active))
        return list(db.scalars(stmt).all())

    def get_by_id(self, db: Session, year_id: uuid.UUID) -> AcademicYear | None:
        stmt = (
            select(AcademicYear)
            .where(AcademicYear.id == year_id)
            .options(selectinload(AcademicYear.semesters))
        )
        return db.scalar(stmt)

    def get_by_name(self, db: Session, name: str) -> AcademicYear | None:
        stmt = select(AcademicYear).where(func.lower(AcademicYear.name) == name.strip().lower())
        return db.scalar(stmt)

    def find_overlapping(
        self,
        db: Session,
        start_date: date,
        end_date: date,
        exclude_id: uuid.UUID | None = None,
    ) -> AcademicYear | None:
        stmt = select(AcademicYear).where(
            AcademicYear.start_date <= end_date,
            AcademicYear.end_date >= start_date,
        )
        if exclude_id is not None:
            stmt = stmt.where(AcademicYear.id != exclude_id)
        return db.scalar(stmt)

    def get_active(self, db: Session) -> AcademicYear | None:
        stmt = (
            select(AcademicYear)
            .where(or_(AcademicYear.is_current.is_(True), AcademicYear.is_active.is_(True)))
            .options(selectinload(AcademicYear.semesters))
            .order_by(AcademicYear.is_current.desc(), AcademicYear.start_date.desc())
        )
        return db.scalars(stmt).first()

    def get_current(self, db: Session) -> AcademicYear | None:
        stmt = (
            select(AcademicYear)
            .where(AcademicYear.is_current.is_(True))
            .options(selectinload(AcademicYear.semesters))
        )
        return db.scalar(stmt)

    def get_semester_by_id(self, db: Session, semester_id: uuid.UUID) -> Semester | None:
        stmt = (
            select(Semester)
            .where(Semester.id == semester_id)
            .options(joinedload(Semester.academic_year))
        )
        return db.scalar(stmt)

    def get_semester_by_year_and_number(
        self, db: Session, academic_year_id: uuid.UUID, number: int
    ) -> Semester | None:
        stmt = select(Semester).where(
            Semester.academic_year_id == academic_year_id,
            Semester.number == number,
        )
        return db.scalar(stmt)

    def find_overlapping_semester(
        self,
        db: Session,
        academic_year_id: uuid.UUID,
        start_date: date,
        end_date: date,
        exclude_id: uuid.UUID | None = None,
    ) -> Semester | None:
        stmt = select(Semester).where(
            Semester.academic_year_id == academic_year_id,
            Semester.start_date.is_not(None),
            Semester.end_date.is_not(None),
            Semester.start_date <= end_date,
            Semester.end_date >= start_date,
        )
        if exclude_id is not None:
            stmt = stmt.where(Semester.id != exclude_id)
        return db.scalar(stmt)

    def list_semesters(
        self,
        db: Session,
        *,
        academic_year_id: uuid.UUID | None = None,
        search: str | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Semester], int]:
        filters = []
        if academic_year_id is not None:
            filters.append(Semester.academic_year_id == academic_year_id)
        if search and search.strip():
            filters.append(Semester.name.ilike(f"%{search.strip()}%"))
        if is_active is not None:
            filters.append(Semester.is_active.is_(is_active))

        total_stmt = select(func.count(Semester.id))
        if filters:
            total_stmt = total_stmt.where(*filters)
        total = int(db.scalar(total_stmt) or 0)

        stmt = (
            select(Semester)
            .options(joinedload(Semester.academic_year))
            .where(*filters)
            .order_by(Semester.academic_year_id.asc(), Semester.number.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(db.scalars(stmt).all()), total

    def deactivate_all(self, db: Session) -> None:
        db.execute(update(AcademicYear).values(is_active=False))

    def clear_current_year(self, db: Session) -> None:
        db.execute(update(AcademicYear).values(is_current=False))

    def clear_current_semester(self, db: Session, academic_year_id: uuid.UUID) -> None:
        db.execute(
            update(Semester)
            .where(Semester.academic_year_id == academic_year_id)
            .values(is_current=False)
        )

    def create_with_semesters(
        self,
        db: Session,
        *,
        name: str,
        start_date: date,
        end_date: date,
        is_active: bool,
        is_current: bool = False,
        semester_count: int = 8,
    ) -> AcademicYear:
        year = AcademicYear(
            name=name.strip(),
            start_date=start_date,
            end_date=end_date,
            is_active=is_active,
            is_current=is_current,
        )
        db.add(year)
        db.flush()

        for num in range(1, semester_count + 1):
            db.add(
                Semester(
                    academic_year_id=year.id,
                    number=num,
                    name=f"Semester {num}",
                    is_active=True,
                    is_current=(num == 1 and is_current),
                )
            )
        db.flush()
        return year

    def count_academic_year_dependencies(self, db: Session, year_id: uuid.UUID) -> dict[str, int]:
        return {
            "semesters": int(
                db.scalar(
                    select(func.count(Semester.id)).where(Semester.academic_year_id == year_id)
                )
                or 0
            ),
            "students": int(
                db.scalar(
                    select(func.count(Student.id)).where(Student.academic_year_id == year_id)
                )
                or 0
            ),
            "sections": int(
                db.scalar(
                    select(func.count(Section.id)).where(Section.academic_year_id == year_id)
                )
                or 0
            ),
            "subjects": int(
                db.scalar(
                    select(func.count(Subject.id)).where(Subject.academic_year_id == year_id)
                )
                or 0
            ),
            "working_days": int(
                db.scalar(
                    select(func.count(WorkingDay.id)).where(
                        WorkingDay.academic_year_id == year_id
                    )
                )
                or 0
            ),
            "timetables": int(
                db.scalar(
                    select(func.count(Timetable.id)).where(
                        Timetable.academic_year_id == year_id
                    )
                )
                or 0
            ),
            "period_configs": int(
                db.scalar(
                    select(func.count(PeriodConfiguration.id)).where(
                        PeriodConfiguration.academic_year_id == year_id
                    )
                )
                or 0
            ),
            "break_configs": int(
                db.scalar(
                    select(func.count(BreakConfiguration.id)).where(
                        BreakConfiguration.academic_year_id == year_id
                    )
                )
                or 0
            ),
        }

    def count_semester_dependencies(self, db: Session, semester_id: uuid.UUID) -> dict[str, int]:
        return {
            "students": int(
                db.scalar(
                    select(func.count(Student.id)).where(Student.semester_id == semester_id)
                )
                or 0
            ),
            "sections": int(
                db.scalar(
                    select(func.count(Section.id)).where(Section.semester_id == semester_id)
                )
                or 0
            ),
            "subjects": int(
                db.scalar(
                    select(func.count(Subject.id)).where(Subject.semester_id == semester_id)
                )
                or 0
            ),
            "working_days": int(
                db.scalar(
                    select(func.count(WorkingDay.id)).where(
                        WorkingDay.semester_id == semester_id
                    )
                )
                or 0
            ),
            "timetables": int(
                db.scalar(
                    select(func.count(Timetable.id)).where(
                        Timetable.semester_id == semester_id
                    )
                )
                or 0
            ),
            "workload_configs": int(
                db.scalar(
                    select(func.count(StaffWorkloadConfiguration.id)).where(
                        StaffWorkloadConfiguration.semester_id == semester_id
                    )
                )
                or 0
            ),
        }
