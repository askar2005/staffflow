import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.class_reporting import (
    IncidentStatus,
    ReportPriority,
    ReportStatus,
    ResolutionCategory,
)


class ReportAttachmentPayload(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(min_length=3, max_length=100)
    content_base64: str = Field(min_length=4)


class ReportCategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None = None
    requires_session: bool
    is_system: bool
    is_active: bool


class ReportCategoryCreate(BaseModel):
    code: str = Field(min_length=2, max_length=60, pattern=r"^[A-Z0-9_]+$")
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=255)
    requires_session: bool = True


class StudentReportableSessionOut(BaseModel):
    timetable_id: uuid.UUID
    timetable_version_number: int
    timetable_session_id: uuid.UUID
    subject_id: uuid.UUID
    subject_code: str
    subject_name: str
    session_type: str
    is_combined_lab: bool
    day_of_week: int
    day_name: str
    start_period_number: int
    duration_periods: int
    scheduled_start_time: str | None = None
    scheduled_end_time: str | None = None
    room_id: uuid.UUID
    room_code: str
    room_name: str
    original_staff_id: uuid.UUID
    original_staff_name: str
    effective_staff_id: uuid.UUID | None = None
    effective_staff_name: str | None = None
    substitute_assignment_id: uuid.UUID | None = None
    substitution_status: str
    section_names: list[str]
    already_reported: bool = False
    existing_report_code: str | None = None


class StudentReportingContextOut(BaseModel):
    student_id: uuid.UUID
    student_name: str
    register_number: str
    department_id: uuid.UUID
    department_code: str
    department_name: str
    academic_year_id: uuid.UUID
    academic_year_name: str
    semester_id: uuid.UUID
    semester_number: int
    semester_name: str
    section_id: uuid.UUID | None = None
    year_of_study: int
    section_name: str
    target_date: date
    is_working_day: bool
    day_name: str
    can_report_session: bool
    reason_if_unavailable: str | None = None
    sessions: list[StudentReportableSessionOut]
    categories: list[ReportCategoryOut]


class StudentReportCreate(BaseModel):
    report_date: date
    timetable_session_id: uuid.UUID | None = None
    category_code: str = Field(min_length=2, max_length=60)
    description: str = Field(min_length=10, max_length=2000)
    attachment: ReportAttachmentPayload | None = None


class AdditionalInfoSubmit(BaseModel):
    additional_info: str = Field(min_length=5, max_length=2000)
    attachment: ReportAttachmentPayload | None = None


class ComplaintAttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    file_name: str
    mime_type: str
    size_bytes: int
    uploader_role: str
    created_at: datetime


class ComplaintFacultyResponseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    report_id: uuid.UUID
    staff_id: uuid.UUID
    staff_name: str | None = None
    explanation: str
    submitted_at: datetime
    attachments: list[ComplaintAttachmentOut] = Field(default_factory=list)


class ComplaintReviewNoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    author_user_id: uuid.UUID
    author_name: str | None = None
    note: str
    is_internal: bool
    created_at: datetime


class ComplaintHistoryEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    report_id: uuid.UUID | None = None
    incident_id: uuid.UUID | None = None
    action: str
    previous_status: str | None = None
    new_status: str | None = None
    actor_user_id: uuid.UUID | None = None
    actor_name: str | None = None
    actor_role: str | None = None
    reason_or_description: str | None = None
    metadata_json: dict[str, Any] | None = None
    created_at: datetime


class StudentReportOut(BaseModel):
    id: uuid.UUID
    report_code: str
    incident_id: uuid.UUID | None = None
    report_date: date
    is_general_issue: bool
    subject_code: str | None = None
    subject_name: str | None = None
    session_type: str | None = None
    is_combined_lab: bool
    day_name: str | None = None
    start_period_number: int | None = None
    duration_periods: int | None = None
    scheduled_start_time: str | None = None
    scheduled_end_time: str | None = None
    room_code: str | None = None
    room_name: str | None = None
    original_staff_name: str | None = None
    effective_staff_name: str | None = None
    substitution_status_snapshot: str | None = None
    category_code: str
    category_name: str
    description: str
    additional_student_info: str | None = None
    info_requested_prompt: str | None = None
    info_requested_at: datetime | None = None
    status: ReportStatus
    priority: ReportPriority
    public_hod_response: str | None = None
    rejection_reason: str | None = None
    resolution_category: ResolutionCategory | None = None
    resolution_description: str | None = None
    resolved_at: datetime | None = None
    submitted_at: datetime
    updated_at: datetime
    attachments: list[ComplaintAttachmentOut] = Field(default_factory=list)


class StudentReportDetailOut(StudentReportOut):
    student_name: str
    register_number: str
    department_name: str
    year_of_study: int
    section_name: str
    faculty_responses: list[ComplaintFacultyResponseOut] = Field(default_factory=list)
    history_events: list[ComplaintHistoryEventOut] = Field(default_factory=list)


class StudentReportListOut(BaseModel):
    items: list[StudentReportOut]
    total: int
    page: int
    page_size: int


class HodReportRowOut(BaseModel):
    id: uuid.UUID
    report_code: str
    incident_id: uuid.UUID | None = None
    incident_code: str | None = None
    related_report_count: int = 1
    student_id: uuid.UUID
    student_name: str
    register_number: str
    department_id: uuid.UUID
    department_code: str
    year_of_study: int
    section_name: str
    report_date: date
    is_general_issue: bool
    subject_code: str | None = None
    subject_name: str | None = None
    start_period_number: int | None = None
    duration_periods: int | None = None
    scheduled_start_time: str | None = None
    scheduled_end_time: str | None = None
    original_staff_name: str | None = None
    effective_staff_name: str | None = None
    room_code: str | None = None
    category_code: str
    category_name: str
    priority: ReportPriority
    status: ReportStatus
    is_shared_with_faculty: bool
    submitted_at: datetime
    updated_at: datetime


class HodReportPageOut(BaseModel):
    items: list[HodReportRowOut]
    total: int
    page: int
    page_size: int


class VerificationEvidenceOut(BaseModel):
    timetable_snapshot_present: bool
    effective_timetable_status: str | None = None
    substitute_assignment_status: str | None = None
    leave_application_code: str | None = None
    room_booking_summary: str | None = None
    faculty_attendance_status: str = "UNAVAILABLE (Attendance integration not configured)"
    student_attachment_count: int = 0
    faculty_response_count: int = 0


class HodReportDetailOut(HodReportRowOut):
    department_name: str
    timetable_id: uuid.UUID | None = None
    timetable_version_number: int | None = None
    timetable_session_id: uuid.UUID | None = None
    substitute_assignment_id: uuid.UUID | None = None
    session_type: str | None = None
    is_combined_lab: bool
    day_name: str | None = None
    room_name: str | None = None
    substitution_status_snapshot: str | None = None
    timetable_snapshot: dict[str, Any] | None = None
    description: str
    additional_student_info: str | None = None
    info_requested_prompt: str | None = None
    info_requested_at: datetime | None = None
    assigned_reviewer_user_id: uuid.UUID | None = None
    assigned_reviewer_name: str | None = None
    shared_with_staff_id: uuid.UUID | None = None
    shared_with_staff_name: str | None = None
    shared_with_faculty_at: datetime | None = None
    public_hod_response: str | None = None
    rejection_reason: str | None = None
    verified_by_name: str | None = None
    verified_at: datetime | None = None
    resolution_category: ResolutionCategory | None = None
    resolution_description: str | None = None
    resolved_by_name: str | None = None
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    verification_evidence: VerificationEvidenceOut
    attachments: list[ComplaintAttachmentOut] = Field(default_factory=list)
    review_notes: list[ComplaintReviewNoteOut] = Field(default_factory=list)
    faculty_responses: list[ComplaintFacultyResponseOut] = Field(default_factory=list)
    related_reports: list[HodReportRowOut] = Field(default_factory=list)
    history_events: list[ComplaintHistoryEventOut] = Field(default_factory=list)


class HodIncidentOut(BaseModel):
    id: uuid.UUID
    incident_code: str
    department_id: uuid.UUID
    department_code: str
    section_id: uuid.UUID | None = None
    report_date: date
    start_period_number: int | None = None
    duration_periods: int | None = None
    subject_code: str | None = None
    subject_name: str | None = None
    original_staff_name: str | None = None
    effective_staff_name: str | None = None
    room_code: str | None = None
    is_combined_lab: bool
    participating_section_names: list[str] = Field(default_factory=list)
    primary_category_code: str
    primary_category_name: str
    report_count: int
    first_report_at: datetime
    latest_report_at: datetime
    priority: ReportPriority
    status: IncidentStatus
    assigned_reviewer_user_id: uuid.UUID | None = None
    is_shared_with_faculty: bool
    resolution_category: ResolutionCategory | None = None
    resolution_description: str | None = None
    resolved_at: datetime | None = None


class HodIncidentDetailOut(HodIncidentOut):
    timetable_session_id: uuid.UUID | None = None
    reports: list[HodReportRowOut] = Field(default_factory=list)
    review_notes: list[ComplaintReviewNoteOut] = Field(default_factory=list)
    history_events: list[ComplaintHistoryEventOut] = Field(default_factory=list)


class HodIncidentPageOut(BaseModel):
    items: list[HodIncidentOut]
    total: int
    page: int
    page_size: int


class HodDashboardSummaryOut(BaseModel):
    total_reports: int
    new_reports: int
    pending_verification: int
    under_investigation: int
    verified_incidents: int
    resolved_reports: int
    rejected_reports: int
    closed_reports: int
    high_priority_incidents: int
    reports_received_today: int


class VerifyReportRequest(BaseModel):
    public_note: str | None = Field(default=None, max_length=1500)
    internal_note: str | None = Field(default=None, max_length=2000)
    mark_under_investigation: bool = False


class RejectReportRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1500)
    internal_note: str | None = Field(default=None, max_length=2000)


class RequestInfoRequest(BaseModel):
    prompt: str = Field(min_length=5, max_length=1500)
    share_with_faculty: bool = False
    internal_note: str | None = Field(default=None, max_length=2000)


class ResolveReportRequest(BaseModel):
    resolution_category: ResolutionCategory
    resolution_description: str = Field(min_length=5, max_length=2000)
    public_response: str | None = Field(default=None, max_length=1500)
    internal_note: str | None = Field(default=None, max_length=2000)


class ReopenReportRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1500)


class CloseReportRequest(BaseModel):
    note: str | None = Field(default=None, max_length=1500)


class AssignReviewerRequest(BaseModel):
    reviewer_user_id: uuid.UUID | None = None
    internal_note: str | None = Field(default=None, max_length=2000)


class AddInternalNoteRequest(BaseModel):
    note: str = Field(min_length=2, max_length=2000)


class ShareWithFacultyRequest(BaseModel):
    staff_id: uuid.UUID | None = None
    note: str | None = Field(default=None, max_length=1000)


class FacultyReportOut(BaseModel):
    id: uuid.UUID
    report_code: str
    report_date: date
    subject_code: str | None = None
    subject_name: str | None = None
    session_type: str | None = None
    is_combined_lab: bool
    day_name: str | None = None
    start_period_number: int | None = None
    duration_periods: int | None = None
    scheduled_start_time: str | None = None
    scheduled_end_time: str | None = None
    room_code: str | None = None
    section_name: str
    year_of_study: int
    category_code: str
    category_name: str
    description: str
    status: ReportStatus
    resolution_category: ResolutionCategory | None = None
    resolution_description: str | None = None
    shared_with_faculty_at: datetime | None = None
    submitted_at: datetime
    responses: list[ComplaintFacultyResponseOut] = Field(default_factory=list)


class FacultyClarificationCreate(BaseModel):
    explanation: str = Field(min_length=5, max_length=2000)
    attachment: ReportAttachmentPayload | None = None


class AnalyticsCountBucket(BaseModel):
    label: str
    count: int
    verified_count: int = 0


class AnalyticsFacultySummary(BaseModel):
    staff_id: uuid.UUID
    staff_name: str
    total_reports: int
    verified_count: int
    resolved_count: int
    rejected_count: int


class HodReportAnalyticsOut(BaseModel):
    total_reports: int
    verified_reports: int
    unverified_or_pending_reports: int
    class_not_conducted_reports: int
    pending_report_count: int
    average_verification_hours: float | None = None
    average_resolution_hours: float | None = None
    by_month: list[AnalyticsCountBucket]
    by_category: list[AnalyticsCountBucket]
    by_section: list[AnalyticsCountBucket]
    by_subject: list[AnalyticsCountBucket]
    by_status: list[AnalyticsCountBucket]
    by_faculty: list[AnalyticsFacultySummary]
    repeated_incidents: list[HodIncidentOut]
