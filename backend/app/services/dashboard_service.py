from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError
from app.models.academic_year import Semester
from app.models.department import Department
from app.models.room import LaboratoryDetails, Room, RoomType
from app.models.section import Section
from app.models.staff import Staff, StaffSubjectEligibility
from app.models.student import Student
from app.models.subject import Subject, SubjectType
from app.models.user import User
from app.repositories.academic_year_repo import AcademicYearRepository
from app.repositories.audit_log_repo import AuditLogRepository
from app.schemas.academic_year import AcademicYearOut, SemesterOut
from app.schemas.dashboard import (
    AuditActivityItem,
    DepartmentOverviewItem,
    FacultyDashboardResponse,
    HodDashboardResponse,
    StudentDashboardResponse,
)
from app.services.auth_service import AuthService


class DashboardService:
    def __init__(self) -> None:
        self.academic_year_repo = AcademicYearRepository()
        self.audit_repo = AuditLogRepository()
        self.auth_service = AuthService()

    def get_hod_dashboard(self, db: Session) -> HodDashboardResponse:
        total_departments = db.scalar(select(func.count(Department.id))) or 0
        active_departments = (
            db.scalar(select(func.count(Department.id)).where(Department.is_active.is_(True)))
            or 0
        )
        total_faculty = db.scalar(select(func.count(Staff.id))) or 0
        active_faculty = (
            db.scalar(select(func.count(Staff.id)).where(Staff.is_active.is_(True))) or 0
        )
        total_students = db.scalar(select(func.count(Student.id))) or 0
        active_students = (
            db.scalar(select(func.count(Student.id)).where(Student.is_active.is_(True))) or 0
        )

        active_year = self.academic_year_repo.get_active(db)
        active_semester = None
        if active_year is not None:
            active_semester = db.scalars(
                select(Semester)
                .where(
                    Semester.academic_year_id == active_year.id,
                    Semester.is_active.is_(True),
                )
                .order_by(Semester.is_current.desc(), Semester.number.asc())
            ).first()

        total_sections = db.scalar(select(func.count(Section.id))) or 0
        total_subjects = db.scalar(select(func.count(Subject.id))) or 0
        theory_subjects = (
            db.scalar(
                select(func.count(Subject.id)).where(Subject.subject_type == SubjectType.THEORY)
            )
            or 0
        )
        practical_subjects = (
            db.scalar(
                select(func.count(Subject.id)).where(
                    Subject.subject_type == SubjectType.PRACTICAL
                )
            )
            or 0
        )
        integrated_subjects = (
            db.scalar(
                select(func.count(Subject.id)).where(
                    Subject.subject_type == SubjectType.INTEGRATED
                )
            )
            or 0
        )
        verified_eligibility_count = (
            db.scalar(
                select(func.count(StaffSubjectEligibility.id)).where(
                    StaffSubjectEligibility.hod_verified.is_(True),
                    StaffSubjectEligibility.eligibility_status == "ELIGIBLE",
                )
            )
            or 0
        )
        total_classrooms = (
            db.scalar(
                select(func.count(Room.id)).where(Room.room_type == RoomType.CLASSROOM)
            )
            or 0
        )
        total_laboratories = db.scalar(select(func.count(LaboratoryDetails.id))) or 0

        dept_rows = list(
            db.scalars(
                select(Department)
                .options(joinedload(Department.hod_user))
                .order_by(Department.name.asc())
            ).all()
        )

        faculty_counts = dict(
            db.execute(
                select(Staff.department_id, func.count(Staff.id)).group_by(Staff.department_id)
            ).all()
        )
        student_counts = dict(
            db.execute(
                select(Student.department_id, func.count(Student.id)).group_by(
                    Student.department_id
                )
            ).all()
        )

        department_overview = [
            DepartmentOverviewItem(
                id=dept.id,
                code=dept.code,
                name=dept.name,
                hod_name=dept.hod_user.full_name if dept.hod_user else None,
                faculty_count=int(faculty_counts.get(dept.id, 0)),
                student_count=int(student_counts.get(dept.id, 0)),
                is_active=dept.is_active,
            )
            for dept in dept_rows
        ]

        recent_logs = self.audit_repo.list_recent(db, limit=10)

        return HodDashboardResponse(
            total_departments=int(total_departments),
            active_departments=int(active_departments),
            total_faculty=int(total_faculty),
            active_faculty=int(active_faculty),
            total_students=int(total_students),
            active_students=int(active_students),
            active_academic_year=(
                AcademicYearOut.model_validate(active_year) if active_year else None
            ),
            active_semester=(
                SemesterOut(
                    id=active_semester.id,
                    academic_year_id=active_semester.academic_year_id,
                    academic_year_name=active_year.name if active_year else None,
                    number=active_semester.number,
                    name=active_semester.name,
                    start_date=active_semester.start_date,
                    end_date=active_semester.end_date,
                    is_active=active_semester.is_active,
                    is_current=active_semester.is_current,
                    created_at=active_semester.created_at,
                    updated_at=active_semester.updated_at,
                )
                if active_semester
                else None
            ),
            total_sections=int(total_sections),
            total_subjects=int(total_subjects),
            theory_subjects=int(theory_subjects),
            practical_subjects=int(practical_subjects),
            integrated_subjects=int(integrated_subjects),
            verified_eligibility_count=int(verified_eligibility_count),
            total_classrooms=int(total_classrooms),
            total_laboratories=int(total_laboratories),
            department_overview=department_overview,
            recent_activities=[AuditActivityItem.model_validate(log) for log in recent_logs],
        )

    def get_faculty_dashboard(self, db: Session, user: User) -> FacultyDashboardResponse:
        profile = self.auth_service.get_current_profile(db, user)
        if profile.staff_profile is None:
            raise NotFoundError("Faculty profile not found for this account.")
        return FacultyDashboardResponse(user=profile.user, profile=profile.staff_profile)

    def get_student_dashboard(self, db: Session, user: User) -> StudentDashboardResponse:
        profile = self.auth_service.get_current_profile(db, user)
        if profile.student_profile is None:
            raise NotFoundError("Student profile not found for this account.")
        return StudentDashboardResponse(user=profile.user, profile=profile.student_profile)
