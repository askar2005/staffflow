import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.staff_config import (
    StaffEligibilityCreate,
    StaffEligibilityOut,
    StaffEligibilityUpdate,
    StaffQualificationCreate,
    StaffQualificationOut,
    StaffQualificationUpdate,
    StaffWorkloadConfigOut,
    StaffWorkloadConfigUpsert,
)
from app.services.staff_config_service import StaffConfigService

router = APIRouter(tags=["Staff Academic Configuration"])
service = StaffConfigService()


@router.get(
    "/staff/{staff_id}/qualifications",
    response_model=list[StaffQualificationOut],
    status_code=status.HTTP_200_OK,
)
def list_staff_qualifications(
    staff_id: uuid.UUID,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StaffQualificationOut]:
    return service.list_qualifications(db, staff_id)


@router.post(
    "/staff/{staff_id}/qualifications",
    response_model=StaffQualificationOut,
    status_code=status.HTTP_201_CREATED,
)
def add_staff_qualification(
    staff_id: uuid.UUID,
    payload: StaffQualificationCreate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> StaffQualificationOut:
    return service.add_qualification(db, staff_id, payload, actor=current_user)


@router.put(
    "/staff/{staff_id}/qualifications/{qualification_id}",
    response_model=StaffQualificationOut,
    status_code=status.HTTP_200_OK,
)
def update_staff_qualification(
    staff_id: uuid.UUID,
    qualification_id: uuid.UUID,
    payload: StaffQualificationUpdate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> StaffQualificationOut:
    return service.update_qualification(
        db, staff_id, qualification_id, payload, actor=current_user
    )


@router.delete(
    "/staff/{staff_id}/qualifications/{qualification_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_staff_qualification(
    staff_id: uuid.UUID,
    qualification_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_qualification(db, staff_id, qualification_id, actor=current_user)
    return MessageResponse(message="Qualification removed successfully.")


@router.get(
    "/staff-eligibility",
    response_model=PaginatedResponse[StaffEligibilityOut],
    status_code=status.HTTP_200_OK,
)
def list_staff_eligibility(
    search: str | None = Query(default=None, max_length=100),
    staff_id: uuid.UUID | None = Query(default=None),
    subject_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    hod_verified: bool | None = Query(default=None),
    eligibility_status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StaffEligibilityOut]:
    return service.list_eligibilities(
        db,
        search=search,
        staff_id=staff_id,
        subject_id=subject_id,
        department_id=department_id,
        hod_verified=hod_verified,
        eligibility_status=eligibility_status,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/staff-eligibility",
    response_model=StaffEligibilityOut,
    status_code=status.HTTP_201_CREATED,
)
def assign_staff_eligibility(
    payload: StaffEligibilityCreate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> StaffEligibilityOut:
    return service.assign_eligibility(db, payload, actor=current_user)


@router.put(
    "/staff-eligibility/{eligibility_id}",
    response_model=StaffEligibilityOut,
    status_code=status.HTTP_200_OK,
)
def update_staff_eligibility(
    eligibility_id: uuid.UUID,
    payload: StaffEligibilityUpdate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> StaffEligibilityOut:
    return service.update_eligibility(db, eligibility_id, payload, actor=current_user)


@router.delete(
    "/staff-eligibility/{eligibility_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_staff_eligibility(
    eligibility_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_eligibility(db, eligibility_id, actor=current_user)
    return MessageResponse(message="Eligibility mapping removed successfully.")


@router.get(
    "/subjects/{subject_id}/eligible-staff",
    response_model=list[StaffEligibilityOut],
    status_code=status.HTTP_200_OK,
)
def get_subject_eligible_staff(
    subject_id: uuid.UUID,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StaffEligibilityOut]:
    return service.list_eligible_staff_for_subject(db, subject_id)


@router.get(
    "/staff/{staff_id}/workload-config",
    response_model=StaffWorkloadConfigOut,
    status_code=status.HTTP_200_OK,
)
def get_staff_workload_config(
    staff_id: uuid.UUID,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StaffWorkloadConfigOut:
    return service.get_workload_config(db, staff_id)


@router.put(
    "/staff/{staff_id}/workload-config",
    response_model=StaffWorkloadConfigOut,
    status_code=status.HTTP_200_OK,
)
def upsert_staff_workload_config(
    staff_id: uuid.UUID,
    payload: StaffWorkloadConfigUpsert,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> StaffWorkloadConfigOut:
    return service.upsert_workload_config(db, staff_id, payload, actor=current_user)
