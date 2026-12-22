import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_roles
from app.core.database import get_db
from app.models.leave_sub import LeaveApplicationStatus, SubstituteAssignmentStatus
from app.models.user import User, UserRole
from app.schemas.leave_sub import (
    ConfirmSubstituteRequest,
    EffectiveTimetableResponse,
    HodCancelDecisionRequest,
    HodLeaveApproveRequest,
    HodLeaveDashboardOut,
    HodLeaveRejectRequest,
    LeaveAffectedSessionOut,
    LeaveApplicationOut,
    LeaveCancelRequest,
    LeaveCreateRequest,
    LeaveDetailOut,
    LeaveTypeConfigOut,
    LeaveTypeUpdateRequest,
    LeaveUpdateRequest,
    ManualSubstituteSelectRequest,
    SubstituteCandidateOut,
    SubstituteDecisionRequest,
    SubstituteRecommendationBundleOut,
)
from app.services.leave_sub_service import LeaveSubService

leave_types_router = APIRouter(prefix="/leave-types", tags=["Leave Types"])
leaves_router = APIRouter(prefix="/leaves", tags=["Faculty Leaves"])
hod_leaves_router = APIRouter(prefix="/hod/leaves", tags=["HOD Leave Management"])
substitutions_router = APIRouter(prefix="/substitutions", tags=["Substitutions"])
effective_router = APIRouter(prefix="/timetables/effective", tags=["Effective Timetables"])

service = LeaveSubService()


# ======================================================================
# Leave Types Configuration
# ======================================================================


@leave_types_router.get(
    "", response_model=list[LeaveTypeConfigOut], status_code=status.HTTP_200_OK
)
def list_leave_types(
    active_only: bool = Query(default=False),
    _: User = Depends(require_roles(UserRole.HOD, UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> list[LeaveTypeConfigOut]:
    return service.list_leave_types(db, active_only=active_only)


@leave_types_router.put(
    "/{leave_type_id}",
    response_model=LeaveTypeConfigOut,
    status_code=status.HTTP_200_OK,
)
def update_leave_type(
    leave_type_id: uuid.UUID,
    payload: LeaveTypeUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> LeaveTypeConfigOut:
    return service.update_leave_type(db, leave_type_id, payload, actor=current_user)


# ======================================================================
# Faculty Leave Application Routes
# ======================================================================


@leaves_router.get(
    "/my", response_model=list[LeaveApplicationOut], status_code=status.HTTP_200_OK
)
def list_my_leaves(
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> list[LeaveApplicationOut]:
    return service.list_my_leaves(db, actor=current_user)


@leaves_router.post("", response_model=LeaveDetailOut, status_code=status.HTTP_201_CREATED)
def create_leave(
    payload: LeaveCreateRequest,
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> LeaveDetailOut:
    return service.create_leave(db, payload, actor=current_user)


@leaves_router.get(
    "/{leave_id}", response_model=LeaveDetailOut, status_code=status.HTTP_200_OK
)
def get_faculty_leave_detail(
    leave_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> LeaveDetailOut:
    return service.get_faculty_leave_detail(db, leave_id, actor=current_user)


@leaves_router.put(
    "/{leave_id}", response_model=LeaveDetailOut, status_code=status.HTTP_200_OK
)
def update_draft_leave(
    leave_id: uuid.UUID,
    payload: LeaveUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> LeaveDetailOut:
    return service.update_draft_leave(db, leave_id, payload, actor=current_user)


@leaves_router.post(
    "/{leave_id}/submit", response_model=LeaveDetailOut, status_code=status.HTTP_200_OK
)
def submit_draft_leave(
    leave_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> LeaveDetailOut:
    return service.submit_draft_leave(db, leave_id, actor=current_user)


@leaves_router.post(
    "/{leave_id}/cancel", response_model=LeaveDetailOut, status_code=status.HTTP_200_OK
)
def cancel_leave(
    leave_id: uuid.UUID,
    payload: LeaveCancelRequest,
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> LeaveDetailOut:
    return service.cancel_leave(db, leave_id, payload, actor=current_user)


@leaves_router.get(
    "/{leave_id}/affected-sessions",
    response_model=list[LeaveAffectedSessionOut],
    status_code=status.HTTP_200_OK,
)
def get_affected_sessions(
    leave_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.FACULTY, UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[LeaveAffectedSessionOut]:
    return service.get_affected_sessions_for_leave(db, leave_id, actor=current_user)


@leaves_router.get("/{leave_id}/attachment", status_code=status.HTTP_200_OK)
def download_leave_attachment(
    leave_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.FACULTY, UserRole.HOD)),
    db: Session = Depends(get_db),
) -> Response:
    content, filename, mime = service.get_leave_attachment_file(
        db, leave_id, actor=current_user
    )
    return Response(
        content=content,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@leaves_router.post(
    "/{leave_id}/recommend-substitutes",
    response_model=list[SubstituteRecommendationBundleOut],
    status_code=status.HTTP_200_OK,
)
def recommend_substitutes(
    leave_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[SubstituteRecommendationBundleOut]:
    return service.recommend_substitutes_for_leave(db, leave_id, actor=current_user)


@leaves_router.get(
    "/{leave_id}/recommendations",
    response_model=list[SubstituteRecommendationBundleOut],
    status_code=status.HTTP_200_OK,
)
def get_recommendations(
    leave_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[SubstituteRecommendationBundleOut]:
    return service.get_recommendations_for_leave(db, leave_id)


@leaves_router.get(
    "/{leave_id}/unresolved-sessions",
    response_model=list[LeaveAffectedSessionOut],
    status_code=status.HTTP_200_OK,
)
def get_unresolved_sessions(
    leave_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[LeaveAffectedSessionOut]:
    return service.get_unresolved_sessions_for_leave(db, leave_id)


# ======================================================================
# HOD Leave Management Routes
# ======================================================================


@hod_leaves_router.get(
    "/dashboard", response_model=HodLeaveDashboardOut, status_code=status.HTTP_200_OK
)
def get_hod_leave_dashboard(
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodLeaveDashboardOut:
    return service.get_hod_dashboard(db)


@hod_leaves_router.get(
    "", response_model=list[LeaveApplicationOut], status_code=status.HTTP_200_OK
)
def list_hod_leaves(
    staff_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    leave_type: str | None = Query(default=None),
    status_filter: LeaveApplicationStatus | None = Query(default=None, alias="status"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[LeaveApplicationOut]:
    return service.list_hod_leaves(
        db,
        staff_id=staff_id,
        department_id=department_id,
        leave_type=leave_type,
        status=status_filter,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )


@hod_leaves_router.get(
    "/{leave_id}", response_model=LeaveDetailOut, status_code=status.HTTP_200_OK
)
def get_hod_leave_detail(
    leave_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> LeaveDetailOut:
    return service.get_hod_leave_detail(db, leave_id)


@hod_leaves_router.post(
    "/{leave_id}/approve", response_model=LeaveDetailOut, status_code=status.HTTP_200_OK
)
def approve_leave(
    leave_id: uuid.UUID,
    payload: HodLeaveApproveRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> LeaveDetailOut:
    return service.approve_leave(db, leave_id, payload, actor=current_user)


@hod_leaves_router.post(
    "/{leave_id}/reject", response_model=LeaveDetailOut, status_code=status.HTTP_200_OK
)
def reject_leave(
    leave_id: uuid.UUID,
    payload: HodLeaveRejectRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> LeaveDetailOut:
    return service.reject_leave(db, leave_id, payload, actor=current_user)


@hod_leaves_router.post(
    "/{leave_id}/cancel-approval",
    response_model=LeaveDetailOut,
    status_code=status.HTTP_200_OK,
)
def decide_cancellation_request(
    leave_id: uuid.UUID,
    payload: HodCancelDecisionRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> LeaveDetailOut:
    return service.decide_cancellation_request(db, leave_id, payload, actor=current_user)


# ======================================================================
# Substitution Workflow Routes
# ======================================================================


@substitutions_router.get(
    "/my", response_model=list[SubstituteCandidateOut], status_code=status.HTTP_200_OK
)
def list_my_substitutions(
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> list[SubstituteCandidateOut]:
    return service.list_my_substitute_assignments(db, actor=current_user)


@substitutions_router.get(
    "", response_model=list[SubstituteCandidateOut], status_code=status.HTTP_200_OK
)
def list_substitutions(
    status_filter: SubstituteAssignmentStatus | None = Query(default=None, alias="status"),
    substitute_staff_id: uuid.UUID | None = Query(default=None),
    leave_application_id: uuid.UUID | None = Query(default=None),
    session_date: date | None = Query(default=None),
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[SubstituteCandidateOut]:
    return service.list_substitutions(
        db,
        status=status_filter,
        substitute_staff_id=substitute_staff_id,
        leave_application_id=leave_application_id,
        session_date=session_date,
    )


@substitutions_router.post(
    "/manual-assign",
    response_model=SubstituteCandidateOut,
    status_code=status.HTTP_200_OK,
)
def assign_manual_substitute(
    payload: ManualSubstituteSelectRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> SubstituteCandidateOut:
    return service.assign_manual_substitute(db, payload, actor=current_user)


@substitutions_router.get(
    "/{assignment_id}",
    response_model=SubstituteCandidateOut,
    status_code=status.HTTP_200_OK,
)
def get_substitution_detail(
    assignment_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> SubstituteCandidateOut:
    return service.get_substitution_detail(db, assignment_id)


@substitutions_router.post(
    "/{assignment_id}/confirm",
    response_model=SubstituteCandidateOut,
    status_code=status.HTTP_200_OK,
)
def confirm_substitution(
    assignment_id: uuid.UUID,
    payload: ConfirmSubstituteRequest = ConfirmSubstituteRequest(),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> SubstituteCandidateOut:
    return service.confirm_substitution(db, assignment_id, payload, actor=current_user)


@substitutions_router.post(
    "/{assignment_id}/reject",
    response_model=SubstituteCandidateOut,
    status_code=status.HTTP_200_OK,
)
def reject_substitution(
    assignment_id: uuid.UUID,
    payload: SubstituteDecisionRequest = SubstituteDecisionRequest(),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> SubstituteCandidateOut:
    return service.reject_substitution(db, assignment_id, payload, actor=current_user)


@substitutions_router.post(
    "/{assignment_id}/cancel",
    response_model=SubstituteCandidateOut,
    status_code=status.HTTP_200_OK,
)
def cancel_substitution(
    assignment_id: uuid.UUID,
    payload: SubstituteDecisionRequest = SubstituteDecisionRequest(),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> SubstituteCandidateOut:
    return service.cancel_substitution(db, assignment_id, payload, actor=current_user)


# ======================================================================
# Effective Timetable Routes (Non-Destructive Overlay)
# ======================================================================


@effective_router.get(
    "", response_model=EffectiveTimetableResponse, status_code=status.HTTP_200_OK
)
def get_effective_overview(
    target_date: date = Query(default_factory=date.today),
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> EffectiveTimetableResponse:
    return service.get_effective_overview(db, target_date)


@effective_router.get(
    "/my-section",
    response_model=EffectiveTimetableResponse,
    status_code=status.HTTP_200_OK,
)
def get_effective_my_section(
    target_date: date = Query(default_factory=date.today),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> EffectiveTimetableResponse:
    return service.get_effective_for_student(db, target_date, actor=current_user)


@effective_router.get(
    "/sections/{section_id}",
    response_model=EffectiveTimetableResponse,
    status_code=status.HTTP_200_OK,
)
def get_effective_section(
    section_id: uuid.UUID,
    target_date: date = Query(default_factory=date.today),
    _: User = Depends(require_roles(UserRole.HOD, UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> EffectiveTimetableResponse:
    return service.get_effective_section(db, section_id, target_date)


@effective_router.get(
    "/staff/{staff_id}",
    response_model=EffectiveTimetableResponse,
    status_code=status.HTTP_200_OK,
)
def get_effective_staff(
    staff_id: uuid.UUID,
    target_date: date = Query(default_factory=date.today),
    current_user: User = Depends(require_roles(UserRole.HOD, UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> EffectiveTimetableResponse:
    return service.get_effective_staff(db, staff_id, target_date, actor=current_user)
