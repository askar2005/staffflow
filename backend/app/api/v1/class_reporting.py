import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_roles
from app.core.database import get_db
from app.models.class_reporting import IncidentStatus, ReportStatus
from app.models.user import User, UserRole
from app.schemas.class_reporting import (
    AddInternalNoteRequest,
    AdditionalInfoSubmit,
    AssignReviewerRequest,
    CloseReportRequest,
    ComplaintHistoryEventOut,
    FacultyClarificationCreate,
    FacultyReportOut,
    HodDashboardSummaryOut,
    HodIncidentDetailOut,
    HodIncidentPageOut,
    HodReportAnalyticsOut,
    HodReportDetailOut,
    HodReportPageOut,
    RejectReportRequest,
    ReopenReportRequest,
    ReportCategoryCreate,
    ReportCategoryOut,
    RequestInfoRequest,
    ResolveReportRequest,
    ShareWithFacultyRequest,
    StudentReportCreate,
    StudentReportDetailOut,
    StudentReportListOut,
    StudentReportingContextOut,
    VerifyReportRequest,
)
from app.services.class_reporting_service import ClassReportingService

student_reports_router = APIRouter(prefix="/student/reports", tags=["Student Class Reports"])
hod_reports_router = APIRouter(prefix="/hod/reports", tags=["HOD Class Reports"])
hod_incidents_router = APIRouter(prefix="/hod/incidents", tags=["HOD Session Incidents"])
faculty_reports_router = APIRouter(prefix="/faculty/reports", tags=["Faculty Report Responses"])
report_attachments_router = APIRouter(prefix="/report-attachments", tags=["Report Attachments"])

service = ClassReportingService()


# ======================================================================
# Student Reporting Endpoints
# ======================================================================


@student_reports_router.get(
    "/context",
    response_model=StudentReportingContextOut,
    status_code=status.HTTP_200_OK,
)
def get_student_reporting_context(
    target_date: date = Query(default_factory=date.today),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentReportingContextOut:
    return service.get_student_reporting_context(db, current_user, target_date)


@student_reports_router.post(
    "",
    response_model=StudentReportDetailOut,
    status_code=status.HTTP_201_CREATED,
)
def submit_student_report(
    payload: StudentReportCreate,
    request: Request,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentReportDetailOut:
    ip = request.client.host if request.client else None
    return service.create_student_report(db, current_user, payload, ip_address=ip)


@student_reports_router.get(
    "/my",
    response_model=StudentReportListOut,
    status_code=status.HTTP_200_OK,
)
def list_my_reports(
    status_filter: ReportStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentReportListOut:
    return service.list_student_reports(
        db, current_user, status_filter=status_filter, page=page, page_size=page_size
    )


@student_reports_router.get(
    "/{report_id}",
    response_model=StudentReportDetailOut,
    status_code=status.HTTP_200_OK,
)
def get_my_report_detail(
    report_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentReportDetailOut:
    return service.get_student_report_detail(db, current_user, report_id)


@student_reports_router.post(
    "/{report_id}/additional-information",
    response_model=StudentReportDetailOut,
    status_code=status.HTTP_200_OK,
)
def submit_additional_information(
    report_id: uuid.UUID,
    payload: AdditionalInfoSubmit,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentReportDetailOut:
    return service.submit_additional_information(db, current_user, report_id, payload)


# ======================================================================
# HOD Reports Dashboard, History & Analytics Endpoints
# ======================================================================


@hod_reports_router.get(
    "/summary",
    response_model=HodDashboardSummaryOut,
    status_code=status.HTTP_200_OK,
)
def get_hod_reports_summary(
    department_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodDashboardSummaryOut:
    return service.get_hod_summary(db, current_user, department_id=department_id)


@hod_reports_router.get(
    "/categories",
    response_model=list[ReportCategoryOut],
    status_code=status.HTTP_200_OK,
)
def list_report_categories(
    active_only: bool = Query(default=False),
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[ReportCategoryOut]:
    return service.list_categories(db, active_only=active_only)


@hod_reports_router.post(
    "/categories",
    response_model=ReportCategoryOut,
    status_code=status.HTTP_201_CREATED,
)
def create_report_category(
    payload: ReportCategoryCreate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> ReportCategoryOut:
    return service.create_category(db, current_user, payload)


@hod_reports_router.get(
    "/history",
    response_model=list[ComplaintHistoryEventOut],
    status_code=status.HTTP_200_OK,
)
def list_hod_complaint_history(
    department_id: uuid.UUID | None = Query(default=None),
    status_filter: ReportStatus | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[ComplaintHistoryEventOut]:
    return service.list_hod_history(
        db,
        current_user,
        department_id=department_id,
        status_filter=status_filter,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )


@hod_reports_router.get(
    "/analytics",
    response_model=HodReportAnalyticsOut,
    status_code=status.HTTP_200_OK,
)
def get_hod_report_analytics(
    department_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodReportAnalyticsOut:
    return service.get_hod_analytics(db, current_user, department_id=department_id)


@hod_reports_router.get(
    "",
    response_model=HodReportPageOut,
    status_code=status.HTTP_200_OK,
)
def list_hod_reports(
    search: str | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    year_of_study: int | None = Query(default=None, ge=1, le=6),
    section_name: str | None = Query(default=None),
    subject_code: str | None = Query(default=None),
    faculty_name: str | None = Query(default=None),
    category_code: str | None = Query(default=None),
    status_filter: ReportStatus | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    sort_by: str = Query(default="latest", pattern=r"^(latest|oldest|priority)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodReportPageOut:
    return service.list_hod_reports(
        db,
        current_user,
        search=search,
        department_id=department_id,
        year_of_study=year_of_study,
        section_name=section_name,
        subject_code=subject_code,
        faculty_name=faculty_name,
        category_code=category_code,
        status_filter=status_filter,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )


@hod_reports_router.get(
    "/{report_id}",
    response_model=HodReportDetailOut,
    status_code=status.HTTP_200_OK,
)
def get_hod_report_detail(
    report_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodReportDetailOut:
    return service.get_hod_report_detail(db, current_user, report_id)


@hod_reports_router.get(
    "/{report_id}/history",
    response_model=list[ComplaintHistoryEventOut],
    status_code=status.HTTP_200_OK,
)
def get_hod_report_history(
    report_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[ComplaintHistoryEventOut]:
    return service.get_hod_report_detail(db, current_user, report_id).history_events


@hod_reports_router.post(
    "/{report_id}/verify",
    response_model=HodReportDetailOut,
    status_code=status.HTTP_200_OK,
)
def verify_hod_report(
    report_id: uuid.UUID,
    payload: VerifyReportRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodReportDetailOut:
    return service.verify_report(db, current_user, report_id, payload)


@hod_reports_router.post(
    "/{report_id}/reject",
    response_model=HodReportDetailOut,
    status_code=status.HTTP_200_OK,
)
def reject_hod_report(
    report_id: uuid.UUID,
    payload: RejectReportRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodReportDetailOut:
    return service.reject_report(db, current_user, report_id, payload)


@hod_reports_router.post(
    "/{report_id}/request-information",
    response_model=HodReportDetailOut,
    status_code=status.HTTP_200_OK,
)
def request_more_information(
    report_id: uuid.UUID,
    payload: RequestInfoRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodReportDetailOut:
    return service.request_information(db, current_user, report_id, payload)


@hod_reports_router.post(
    "/{report_id}/share-with-faculty",
    response_model=HodReportDetailOut,
    status_code=status.HTTP_200_OK,
)
def share_report_with_faculty(
    report_id: uuid.UUID,
    payload: ShareWithFacultyRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodReportDetailOut:
    return service.share_with_faculty(db, current_user, report_id, payload)


@hod_reports_router.post(
    "/{report_id}/notes",
    response_model=HodReportDetailOut,
    status_code=status.HTTP_200_OK,
)
def add_internal_review_note(
    report_id: uuid.UUID,
    payload: AddInternalNoteRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodReportDetailOut:
    return service.add_internal_note(db, current_user, report_id, payload)


@hod_reports_router.post(
    "/{report_id}/resolve",
    response_model=HodReportDetailOut,
    status_code=status.HTTP_200_OK,
)
def resolve_hod_report(
    report_id: uuid.UUID,
    payload: ResolveReportRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodReportDetailOut:
    return service.resolve_report(db, current_user, report_id, payload)


@hod_reports_router.post(
    "/{report_id}/reopen",
    response_model=HodReportDetailOut,
    status_code=status.HTTP_200_OK,
)
def reopen_hod_report(
    report_id: uuid.UUID,
    payload: ReopenReportRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodReportDetailOut:
    return service.reopen_report(db, current_user, report_id, payload)


@hod_reports_router.post(
    "/{report_id}/close",
    response_model=HodReportDetailOut,
    status_code=status.HTTP_200_OK,
)
def close_hod_report(
    report_id: uuid.UUID,
    payload: CloseReportRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodReportDetailOut:
    return service.close_report(db, current_user, report_id, payload)


# ======================================================================
# HOD Session Incidents Endpoints
# ======================================================================


@hod_incidents_router.get(
    "",
    response_model=HodIncidentPageOut,
    status_code=status.HTTP_200_OK,
)
def list_hod_incidents(
    department_id: uuid.UUID | None = Query(default=None),
    status_filter: IncidentStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodIncidentPageOut:
    return service.list_hod_incidents(
        db, current_user, department_id=department_id, status_filter=status_filter, page=page, page_size=page_size
    )


@hod_incidents_router.get(
    "/{incident_id}",
    response_model=HodIncidentDetailOut,
    status_code=status.HTTP_200_OK,
)
def get_hod_incident_detail(
    incident_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodIncidentDetailOut:
    return service.get_hod_incident_detail(db, current_user, incident_id)


@hod_incidents_router.get(
    "/{incident_id}/history",
    response_model=list[ComplaintHistoryEventOut],
    status_code=status.HTTP_200_OK,
)
def get_hod_incident_history(
    incident_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[ComplaintHistoryEventOut]:
    return service.get_hod_incident_detail(db, current_user, incident_id).history_events


@hod_incidents_router.post(
    "/{incident_id}/assign",
    response_model=HodIncidentDetailOut,
    status_code=status.HTTP_200_OK,
)
def assign_incident_reviewer(
    incident_id: uuid.UUID,
    payload: AssignReviewerRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodIncidentDetailOut:
    return service.assign_incident_reviewer(db, current_user, incident_id, payload)


@hod_incidents_router.post(
    "/{incident_id}/verify",
    response_model=HodIncidentDetailOut,
    status_code=status.HTTP_200_OK,
)
def verify_hod_incident(
    incident_id: uuid.UUID,
    payload: VerifyReportRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodIncidentDetailOut:
    return service.verify_incident(db, current_user, incident_id, payload)


@hod_incidents_router.post(
    "/{incident_id}/resolve",
    response_model=HodIncidentDetailOut,
    status_code=status.HTTP_200_OK,
)
def resolve_hod_incident(
    incident_id: uuid.UUID,
    payload: ResolveReportRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodIncidentDetailOut:
    return service.resolve_incident(db, current_user, incident_id, payload)


# ======================================================================
# Faculty Clarification Endpoints
# ======================================================================


@faculty_reports_router.get(
    "",
    response_model=list[FacultyReportOut],
    status_code=status.HTTP_200_OK,
)
def list_faculty_shared_reports(
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> list[FacultyReportOut]:
    return service.list_faculty_reports(db, current_user)


@faculty_reports_router.get(
    "/{report_id}",
    response_model=FacultyReportOut,
    status_code=status.HTTP_200_OK,
)
def get_faculty_shared_report_detail(
    report_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> FacultyReportOut:
    return service.get_faculty_report_detail(db, current_user, report_id)


@faculty_reports_router.post(
    "/{report_id}/response",
    response_model=FacultyReportOut,
    status_code=status.HTTP_200_OK,
)
def submit_faculty_clarification(
    report_id: uuid.UUID,
    payload: FacultyClarificationCreate,
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> FacultyReportOut:
    return service.submit_faculty_response(db, current_user, report_id, payload)


# ======================================================================
# Attachment Download Endpoint
# ======================================================================


@report_attachments_router.get(
    "/{attachment_id}",
    status_code=status.HTTP_200_OK,
)
def download_report_attachment(
    attachment_id: uuid.UUID,
    current_user: User = Depends(
        require_roles(UserRole.STUDENT, UserRole.FACULTY, UserRole.HOD)
    ),
    db: Session = Depends(get_db),
) -> Response:
    content, filename, mime = service.get_attachment_file(db, current_user, attachment_id)
    return Response(
        content=content,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
