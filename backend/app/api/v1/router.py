from fastapi import APIRouter

from app.api.v1 import (
    academic_config,
    academic_years,
    auth,
    bulk_import,
    class_reporting,
    dashboard,
    departments,
    faculty,
    leave_sub,
    notifications,
    reminders,
    rooms,
    sections,
    semesters,
    staff_config,
    students,
    subjects,
    timetables,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(bulk_import.router)
api_router.include_router(dashboard.router)
api_router.include_router(academic_years.router)
api_router.include_router(semesters.router)
api_router.include_router(sections.router)
api_router.include_router(academic_config.router)
api_router.include_router(departments.router)
# Mount faculty_reports_router BEFORE faculty.router so /faculty/reports is not shadowed by /faculty/{staff_pk}
api_router.include_router(class_reporting.faculty_reports_router)
api_router.include_router(faculty.router)
api_router.include_router(staff_config.router)
api_router.include_router(students.router)
api_router.include_router(subjects.router)
api_router.include_router(rooms.rooms_router)
api_router.include_router(rooms.labs_router)
# Mount effective timetable overlay BEFORE timetables.router so /timetables/effective is not shadowed by /{timetable_id}
api_router.include_router(leave_sub.effective_router)
api_router.include_router(timetables.router)
api_router.include_router(leave_sub.leave_types_router)
api_router.include_router(leave_sub.leaves_router)
api_router.include_router(leave_sub.hod_leaves_router)
api_router.include_router(leave_sub.substitutions_router)
api_router.include_router(notifications.router)
api_router.include_router(reminders.reminders_router)
api_router.include_router(reminders.hod_notifications_router)
api_router.include_router(class_reporting.student_reports_router)
api_router.include_router(class_reporting.hod_reports_router)
api_router.include_router(class_reporting.hod_incidents_router)
api_router.include_router(class_reporting.report_attachments_router)
