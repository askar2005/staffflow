import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BadRequestError, ConflictError
from app.models.academic_year import AcademicYear, Semester
from app.models.student import Student

ENGINEERING_COURSE_DURATION_YEARS = 4


@dataclass(frozen=True)
class ResolvedStudentAcademicContext:
    academic_year: AcademicYear
    semester: Semester
    current_year: int
    admission_year: int
    graduation_year: int
    batch_academic_year: str
    course_duration_years: int = ENGINEERING_COURSE_DURATION_YEARS


class StudentAcademicService:
    """Centralized, reusable academic batch and semester calculation for 4-year engineering students."""

    def validate_current_year(self, current_year: int) -> int:
        if current_year < 1 or current_year > ENGINEERING_COURSE_DURATION_YEARS:
            raise BadRequestError(
                f"Current year of study must be between 1 and {ENGINEERING_COURSE_DURATION_YEARS}."
            )
        return current_year

    def normalize_and_validate_register_number(
        self,
        db: Session,
        register_number: str,
        *,
        exclude_student_id: uuid.UUID | None = None,
    ) -> str:
        cleaned = register_number.strip().upper()
        if len(cleaned) < 3:
            raise BadRequestError("Register number must be at least 3 characters.")
        if len(cleaned) > 40:
            raise BadRequestError("Register number cannot exceed 40 characters.")

        stmt = select(Student).where(func.upper(Student.register_number) == cleaned)
        existing = db.scalar(stmt)
        if existing is not None and existing.id != exclude_student_id:
            raise ConflictError(
                f"Register number '{cleaned}' is already registered to another student."
            )
        return cleaned

    def get_single_active_academic_year(self, db: Session) -> AcademicYear:
        current_years = list(
            db.scalars(
                select(AcademicYear)
                .where(AcademicYear.is_current.is_(True))
                .options(selectinload(AcademicYear.semesters))
            ).all()
        )
        if len(current_years) > 1:
            raise BadRequestError(
                "Multiple current academic years are configured. Please ask HOD to mark only one academic year as current."
            )
        if len(current_years) == 1:
            return current_years[0]

        active_years = list(
            db.scalars(
                select(AcademicYear)
                .where(AcademicYear.is_active.is_(True))
                .options(selectinload(AcademicYear.semesters))
            ).all()
        )
        if len(active_years) > 1:
            raise BadRequestError(
                "Multiple active academic years are configured. Please ask HOD to activate only one academic year."
            )
        if len(active_years) == 0:
            raise BadRequestError(
                "No active academic year is configured by the HOD. Please contact administration."
            )
        return active_years[0]

    def calculate_batch_years(
        self, academic_year: AcademicYear, current_year: int
    ) -> tuple[int, int, str]:
        self.validate_current_year(current_year)
        start_year = academic_year.start_date.year
        admission_year = start_year - (current_year - 1)
        graduation_year = admission_year + ENGINEERING_COURSE_DURATION_YEARS
        batch_academic_year = f"{admission_year}-{graduation_year}"
        return admission_year, graduation_year, batch_academic_year

    def resolve_semester_for_year(
        self,
        academic_year: AcademicYear,
        current_year: int,
        *,
        reference_date: date | None = None,
    ) -> Semester:
        self.validate_current_year(current_year)
        first_sem_num = (current_year * 2) - 1
        second_sem_num = current_year * 2
        allowed_nums = (first_sem_num, second_sem_num)

        pair_sems = [s for s in academic_year.semesters if s.number in allowed_nums]
        if not pair_sems:
            raise BadRequestError(
                f"Semesters {first_sem_num} and {second_sem_num} are not configured in academic year {academic_year.name}."
            )

        # 1. Explicit is_current within this year's semester pair
        current_in_pair = [s for s in pair_sems if s.is_current]
        if len(current_in_pair) > 1:
            raise BadRequestError(
                f"Both Semester {first_sem_num} and Semester {second_sem_num} are marked current. "
                "Please ask HOD to keep only one current semester."
            )
        if len(current_in_pair) == 1:
            if not current_in_pair[0].is_active:
                raise BadRequestError(
                    f"Configured current semester ({current_in_pair[0].name}) is inactive."
                )
            return current_in_pair[0]

        # 2. Institution-wide current semester parity (odd vs even term)
        all_current = [s for s in academic_year.semesters if s.is_current]
        if len(all_current) == 1:
            is_odd_cycle = all_current[0].number % 2 == 1
            target_num = first_sem_num if is_odd_cycle else second_sem_num
            matched = next((s for s in pair_sems if s.number == target_num), None)
            if matched is None or not matched.is_active:
                raise BadRequestError(
                    f"Matching Semester {target_num} for {academic_year.name} is not active."
                )
            return matched

        # 3. Single active semester within the year's pair
        active_in_pair = [s for s in pair_sems if s.is_active]
        if len(active_in_pair) == 0:
            raise BadRequestError(
                f"No active semester is configured for Year {current_year} in {academic_year.name}."
            )
        if len(active_in_pair) == 1:
            return active_in_pair[0]

        # 4. Disambiguate using HOD-configured semester date ranges if available
        today = reference_date or date.today()
        date_matched = [
            s
            for s in active_in_pair
            if s.start_date is not None
            and s.end_date is not None
            and s.start_date <= today <= s.end_date
        ]
        if len(date_matched) == 1:
            return date_matched[0]

        raise BadRequestError(
            f"Multiple active semesters ({first_sem_num} and {second_sem_num}) exist for Year {current_year} "
            f"in {academic_year.name}. Please ask HOD to mark the active semester as current."
        )

    def resolve_academic_context(
        self,
        db: Session,
        current_year: int,
        *,
        academic_year_override: AcademicYear | None = None,
    ) -> ResolvedStudentAcademicContext:
        validated_year = self.validate_current_year(current_year)
        ay = academic_year_override or self.get_single_active_academic_year(db)
        admission_year, graduation_year, batch_str = self.calculate_batch_years(
            ay, validated_year
        )
        semester = self.resolve_semester_for_year(ay, validated_year)
        return ResolvedStudentAcademicContext(
            academic_year=ay,
            semester=semester,
            current_year=validated_year,
            admission_year=admission_year,
            graduation_year=graduation_year,
            batch_academic_year=batch_str,
        )
