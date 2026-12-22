import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.leave_sub import (
    CancellationRequestStatus,
    LeaveApplicationStatus,
    NotificationType,
    SubstituteAssignmentStatus,
)


class LeaveTypeConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None = None
    default_annual_quota: int | None = None
    allow_past_dates: bool
    requires_document: bool
    is_active: bool


class LeaveTypeUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=255)
    default_annual_quota: int | None = Field(default=None, ge=0, le=365)
    allow_past_dates: bool | None = None
    requires_document: bool | None = None
    is_active: bool | None = None


class LeaveAttachmentPayload(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(min_length=3, max_length=100)
    content_base64: str = Field(min_length=1)


class LeaveCreateRequest(BaseModel):
    leave_type: str = Field(min_length=2, max_length=40)
    start_date: date
    end_date: date
    is_partial_day: bool = False
    start_period_number: int | None = Field(default=None, ge=1, le=12)
    end_period_number: int | None = Field(default=None, ge=1, le=12)
    reason: str = Field(min_length=5, max_length=2000)
    submit: bool = True
    attachment: LeaveAttachmentPayload | None = None


class LeaveUpdateRequest(BaseModel):
    leave_type: str = Field(min_length=2, max_length=40)
    start_date: date
    end_date: date
    is_partial_day: bool = False
    start_period_number: int | None = Field(default=None, ge=1, le=12)
    end_period_number: int | None = Field(default=None, ge=1, le=12)
    reason: str = Field(min_length=5, max_length=2000)
    attachment: LeaveAttachmentPayload | None = None
    remove_attachment: bool = False


class LeaveCancelRequest(BaseModel):
    reason: str = Field(default="Cancelled by applicant.", min_length=3, max_length=500)


class HodLeaveApproveRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=1000)


class HodLeaveRejectRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


class HodCancelDecisionRequest(BaseModel):
    approve: bool
    comment: str | None = Field(default=None, max_length=1000)


class LeaveApprovalHistoryOut(BaseModel):
    id: uuid.UUID
    action: str
    from_status: str | None = None
    to_status: str
    comment: str | None = None
    actor_name: str | None = None
    created_at: datetime


class SubstituteCandidateOut(BaseModel):
    id: uuid.UUID
    affected_session_id: uuid.UUID
    leave_application_id: uuid.UUID
    timetable_session_id: uuid.UUID
    session_date: date
    day_name: str
    start_period_number: int
    duration_periods: int
    subject_id: uuid.UUID
    subject_code: str
    subject_name: str
    room_code: str
    section_names: list[str]
    original_staff_id: uuid.UUID
    original_staff_name: str
    substitute_staff_id: uuid.UUID | None = None
    substitute_staff_code: str | None = None
    substitute_staff_name: str | None = None
    status: SubstituteAssignmentStatus
    recommendation_score: float
    recommendation_rank: int | None = None
    current_weekly_hours: int | None = None
    max_weekly_hours: int | None = None
    remaining_capacity_hours: int | None = None
    reasoning: list[str] = Field(default_factory=list)
    score_breakdown: dict[str, Any] | None = None
    assigned_at: datetime | None = None
    cancelled_at: datetime | None = None
    notes: str | None = None


class RejectedCandidateOut(BaseModel):
    staff_id: str
    staff_code: str
    full_name: str
    reason_code: str
    reason: str


class LeaveAffectedSessionOut(BaseModel):
    id: uuid.UUID
    leave_application_id: uuid.UUID
    timetable_id: uuid.UUID
    timetable_session_id: uuid.UUID
    session_date: date
    day_of_week: int
    day_name: str
    start_period_number: int
    duration_periods: int
    session_type: str
    is_combined_lab: bool
    subject_id: uuid.UUID
    subject_code: str
    subject_name: str
    room_id: uuid.UUID
    room_code: str
    original_staff_id: uuid.UUID
    original_staff_name: str
    participating_section_ids: list[str]
    section_names: list[str]
    status: SubstituteAssignmentStatus
    confirmed_substitute_staff_id: uuid.UUID | None = None
    confirmed_substitute_name: str | None = None
    candidates: list[SubstituteCandidateOut] = Field(default_factory=list)


class SubstituteRecommendationBundleOut(BaseModel):
    affected_session: LeaveAffectedSessionOut
    candidates: list[SubstituteCandidateOut]
    rejected_candidates: list[RejectedCandidateOut]
    is_unresolved: bool


class LeaveApplicationOut(BaseModel):
    id: uuid.UUID
    application_code: str
    staff_id: uuid.UUID
    staff_code: str
    staff_name: str
    department_id: uuid.UUID
    department_code: str
    department_name: str
    leave_type: str
    start_date: date
    end_date: date
    is_partial_day: bool
    start_period_number: int | None = None
    end_period_number: int | None = None
    reason: str
    attachment_name: str | None = None
    attachment_mime_type: str | None = None
    attachment_size_bytes: int | None = None
    status: LeaveApplicationStatus
    cancellation_request_status: CancellationRequestStatus
    cancellation_reason: str | None = None
    hod_comment: str | None = None
    submitted_at: datetime | None = None
    reviewed_at: datetime | None = None
    cancelled_at: datetime | None = None
    affected_sessions_count: int = 0
    confirmed_substitutes_count: int = 0
    unresolved_sessions_count: int = 0
    created_at: datetime
    updated_at: datetime


class LeaveDetailOut(LeaveApplicationOut):
    approval_history: list[LeaveApprovalHistoryOut] = Field(default_factory=list)
    affected_sessions: list[LeaveAffectedSessionOut] = Field(default_factory=list)


class HodLeaveDashboardOut(BaseModel):
    total_applications: int
    pending_applications: int
    approved_applications: int
    rejected_applications: int
    today_absences: int
    upcoming_approved_leaves: int
    classes_requiring_substitute: int
    substitutes_awaiting_confirmation: int
    unresolved_sessions: int


class ConfirmSubstituteRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=255)


class SubstituteDecisionRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=255)


class ManualSubstituteSelectRequest(BaseModel):
    affected_session_id: uuid.UUID
    substitute_staff_id: uuid.UUID
    notes: str | None = Field(default=None, max_length=255)


class EffectiveSessionOut(BaseModel):
    session_date: date
    day_of_week: int
    day_name: str
    start_period_number: int
    duration_periods: int
    timetable_id: uuid.UUID
    timetable_session_id: uuid.UUID
    subject_id: uuid.UUID
    subject_code: str
    subject_name: str
    session_type: str
    is_combined_lab: bool
    room_id: uuid.UUID
    room_code: str
    room_name: str
    section_names: list[str]
    original_staff_id: uuid.UUID
    original_staff_name: str
    effective_staff_id: uuid.UUID | None = None
    effective_staff_name: str | None = None
    is_substituted: bool = False
    is_faculty_on_leave_unresolved: bool = False
    substitution_status: str = "REGULAR"  # REGULAR, CONFIRMED_SUBSTITUTE, ON_LEAVE_UNRESOLVED
    substitute_assignment_id: uuid.UUID | None = None


class EffectiveTimetableResponse(BaseModel):
    target_date: date
    day_of_week: int
    day_name: str
    is_working_day: bool
    timetable_id: uuid.UUID | None = None
    timetable_name: str | None = None
    entity_type: str  # SECTION, STAFF, OVERVIEW
    entity_label: str
    sessions: list[EffectiveSessionOut] = Field(default_factory=list)


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recipient_user_id: uuid.UUID
    title: str
    message: str
    notification_type: NotificationType
    related_leave_id: uuid.UUID | None = None
    related_session_id: uuid.UUID | None = None
    action_url: str | None = None
    is_read: bool
    read_at: datetime | None = None
    extra_data: dict[str, Any] | None = None
    created_at: datetime


class UnreadCountOut(BaseModel):
    unread_count: int
