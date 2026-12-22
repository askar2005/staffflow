import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.academic_year import AcademicYearOut, SemesterOut
from app.schemas.auth import StaffProfileSummary, StudentProfileSummary, UserSummary


class AuditActivityItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    entity_type: str
    entity_id: str | None = None
    summary: str
    created_at: datetime


class DepartmentOverviewItem(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    hod_name: str | None = None
    faculty_count: int
    student_count: int
    is_active: bool


class HodDashboardResponse(BaseModel):
    total_departments: int
    active_departments: int
    total_faculty: int
    active_faculty: int
    total_students: int
    active_students: int
    active_academic_year: AcademicYearOut | None = None
    active_semester: SemesterOut | None = None
    total_sections: int = 0
    total_subjects: int = 0
    theory_subjects: int = 0
    practical_subjects: int = 0
    integrated_subjects: int = 0
    verified_eligibility_count: int = 0
    total_classrooms: int = 0
    total_laboratories: int = 0
    department_overview: list[DepartmentOverviewItem]
    recent_activities: list[AuditActivityItem]


class FacultyDashboardResponse(BaseModel):
    user: UserSummary
    profile: StaffProfileSummary


class StudentDashboardResponse(BaseModel):
    user: UserSummary
    profile: StudentProfileSummary
