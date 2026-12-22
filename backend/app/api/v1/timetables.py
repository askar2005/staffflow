import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_roles
from app.core.database import get_db
from app.models.timetable import TimetableStatus
from app.models.user import User, UserRole
from app.schemas.common import MessageResponse
from app.schemas.timetable import (
    AlternativeSlotOut,
    ConflictReportOut,
    GenerationJobOut,
    ReadinessCheckOut,
    ReadinessCheckRequest,
    RoomTimetableViewOut,
    SessionSwapRequest,
    SessionUpdateRequest,
    StaffTimetableViewOut,
    StaffWorkloadSummaryOut,
    TimetableDetailOut,
    TimetableGenerateRequest,
    TimetableGridResponse,
    TimetableSessionOut,
    TimetableSummaryOut,
    TimetableVersionOut,
)
from app.services.timetable_service import TimetableService

router = APIRouter(prefix="/timetables", tags=["Timetables"])
service = TimetableService()


@router.post(
    "/readiness",
    response_model=ReadinessCheckOut,
    status_code=status.HTTP_200_OK,
)
def check_readiness(
    payload: ReadinessCheckRequest,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> ReadinessCheckOut:
    return service.check_readiness(db, payload)


@router.post(
    "/generate",
    response_model=GenerationJobOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def generate_timetable(
    payload: TimetableGenerateRequest,
    run_sync: bool = Query(default=False),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> GenerationJobOut:
    return service.start_generation_job(
        db, payload, actor=current_user, run_sync=run_sync
    )


@router.get(
    "/generation/{job_id}",
    response_model=GenerationJobOut,
    status_code=status.HTTP_200_OK,
)
def get_generation_job(
    job_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> GenerationJobOut:
    return service.get_generation_job(db, job_id)


@router.post(
    "/generation/{job_id}/cancel",
    response_model=GenerationJobOut,
    status_code=status.HTTP_200_OK,
)
def cancel_generation_job(
    job_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> GenerationJobOut:
    return service.cancel_generation_job(db, job_id)


@router.get(
    "/published/my-faculty",
    response_model=StaffTimetableViewOut,
    status_code=status.HTTP_200_OK,
)
def get_my_faculty_published_timetable(
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> StaffTimetableViewOut:
    return service.get_published_for_faculty(db, current_user)


@router.get(
    "/published/my-section",
    response_model=TimetableGridResponse,
    status_code=status.HTTP_200_OK,
)
def get_my_student_published_timetable(
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> TimetableGridResponse:
    return service.get_published_for_student(db, current_user)


@router.get(
    "",
    response_model=list[TimetableSummaryOut],
    status_code=status.HTTP_200_OK,
)
def list_timetables(
    academic_year_id: uuid.UUID | None = Query(default=None),
    semester_id: uuid.UUID | None = Query(default=None),
    status_filter: TimetableStatus | None = Query(default=None, alias="status"),
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[TimetableSummaryOut]:
    return service.list_timetables(
        db,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        status=status_filter,
    )


@router.get(
    "/{timetable_id}",
    response_model=TimetableDetailOut,
    status_code=status.HTTP_200_OK,
)
def get_timetable_detail(
    timetable_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> TimetableDetailOut:
    return service.get_timetable_detail(db, timetable_id)


@router.get(
    "/{timetable_id}/sections/{section_id}",
    response_model=TimetableGridResponse,
    status_code=status.HTTP_200_OK,
)
def get_section_timetable(
    timetable_id: uuid.UUID,
    section_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> TimetableGridResponse:
    return service.get_section_grid(db, timetable_id, section_id)


@router.get(
    "/{timetable_id}/staff",
    response_model=list[StaffWorkloadSummaryOut],
    status_code=status.HTTP_200_OK,
)
def list_staff_workloads(
    timetable_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[StaffWorkloadSummaryOut]:
    return service.list_staff_workloads(db, timetable_id)


@router.get(
    "/{timetable_id}/staff/{staff_id}",
    response_model=StaffTimetableViewOut,
    status_code=status.HTTP_200_OK,
)
def get_staff_timetable(
    timetable_id: uuid.UUID,
    staff_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> StaffTimetableViewOut:
    return service.get_staff_grid(db, timetable_id, staff_id)


@router.get(
    "/{timetable_id}/rooms/{room_id}",
    response_model=RoomTimetableViewOut,
    status_code=status.HTTP_200_OK,
)
def get_room_timetable(
    timetable_id: uuid.UUID,
    room_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> RoomTimetableViewOut:
    return service.get_room_grid(db, timetable_id, room_id)


@router.post(
    "/{timetable_id}/validate",
    response_model=ConflictReportOut,
    status_code=status.HTTP_200_OK,
)
def validate_timetable(
    timetable_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> ConflictReportOut:
    return service.validate_and_get_conflicts(db, timetable_id, persist_status=True)


@router.get(
    "/{timetable_id}/conflicts",
    response_model=ConflictReportOut,
    status_code=status.HTTP_200_OK,
)
def get_timetable_conflicts(
    timetable_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> ConflictReportOut:
    return service.validate_and_get_conflicts(db, timetable_id, persist_status=False)


@router.put(
    "/{timetable_id}/sessions/{session_id}",
    response_model=TimetableSessionOut,
    status_code=status.HTTP_200_OK,
)
def update_timetable_session(
    timetable_id: uuid.UUID,
    session_id: uuid.UUID,
    payload: SessionUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> TimetableSessionOut:
    return service.update_session(
        db, timetable_id, session_id, payload, actor=current_user
    )


@router.get(
    "/{timetable_id}/sessions/{session_id}/alternatives",
    response_model=list[AlternativeSlotOut],
    status_code=status.HTTP_200_OK,
)
def get_alternative_slots(
    timetable_id: uuid.UUID,
    session_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[AlternativeSlotOut]:
    return service.suggest_alternatives(db, timetable_id, session_id)


@router.post(
    "/{timetable_id}/sessions/swap",
    response_model=TimetableDetailOut,
    status_code=status.HTTP_200_OK,
)
def swap_timetable_sessions(
    timetable_id: uuid.UUID,
    payload: SessionSwapRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> TimetableDetailOut:
    return service.swap_sessions(db, timetable_id, payload, actor=current_user)


@router.post(
    "/{timetable_id}/sessions/{session_id}/lock",
    response_model=TimetableSessionOut,
    status_code=status.HTTP_200_OK,
)
def lock_timetable_session(
    timetable_id: uuid.UUID,
    session_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> TimetableSessionOut:
    return service.set_session_lock(
        db, timetable_id, session_id, locked=True, actor=current_user
    )


@router.post(
    "/{timetable_id}/sessions/{session_id}/unlock",
    response_model=TimetableSessionOut,
    status_code=status.HTTP_200_OK,
)
def unlock_timetable_session(
    timetable_id: uuid.UUID,
    session_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> TimetableSessionOut:
    return service.set_session_lock(
        db, timetable_id, session_id, locked=False, actor=current_user
    )


@router.post(
    "/{timetable_id}/approve",
    response_model=TimetableDetailOut,
    status_code=status.HTTP_200_OK,
)
def approve_timetable(
    timetable_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> TimetableDetailOut:
    return service.approve_timetable(db, timetable_id, actor=current_user)


@router.post(
    "/{timetable_id}/publish",
    response_model=TimetableDetailOut,
    status_code=status.HTTP_200_OK,
)
def publish_timetable(
    timetable_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> TimetableDetailOut:
    return service.publish_timetable(db, timetable_id, actor=current_user)


@router.get(
    "/{timetable_id}/versions",
    response_model=list[TimetableVersionOut],
    status_code=status.HTTP_200_OK,
)
def list_timetable_versions(
    timetable_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[TimetableVersionOut]:
    return service.list_versions(db, timetable_id)


@router.post(
    "/{timetable_id}/versions/{version_id}/restore",
    response_model=TimetableDetailOut,
    status_code=status.HTTP_200_OK,
)
def restore_timetable_version(
    timetable_id: uuid.UUID,
    version_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> TimetableDetailOut:
    return service.restore_version(
        db, timetable_id, version_id, actor=current_user
    )


@router.post(
    "/{timetable_id}/archive",
    response_model=TimetableDetailOut,
    status_code=status.HTTP_200_OK,
)
def archive_timetable(
    timetable_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> TimetableDetailOut:
    return service.archive_timetable(db, timetable_id, actor=current_user)


@router.delete(
    "/{timetable_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_timetable(
    timetable_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_timetable(db, timetable_id, actor=current_user)
    return MessageResponse(message="Timetable deleted successfully.")


@router.delete(
    "/{timetable_id}/sessions/{session_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_timetable_session(
    timetable_id: uuid.UUID,
    session_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_session(db, timetable_id, session_id, actor=current_user)
    return MessageResponse(message="Timetable session deleted successfully.")
