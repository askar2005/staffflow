import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_roles
from app.core.database import get_db
from app.models.staff import EmploymentStatus
from app.models.user import User, UserRole
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.faculty import (
    FacultyCreate,
    FacultyDetailOut,
    FacultyListItemOut,
    FacultyUpdate,
    StatusToggleRequest,
)
from app.services.faculty_service import FacultyService

router = APIRouter(prefix="/faculty", tags=["Faculty"])
service = FacultyService()


@router.get(
    "",
    response_model=PaginatedResponse[FacultyListItemOut],
    status_code=status.HTTP_200_OK,
)
def list_faculty(
    search: str | None = Query(default=None, max_length=100),
    department_id: uuid.UUID | None = Query(default=None),
    employment_status: EmploymentStatus | None = Query(default=None),
    qualification: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FacultyListItemOut]:
    return service.list_faculty(
        db,
        search=search,
        department_id=department_id,
        employment_status=employment_status,
        qualification=qualification,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=FacultyDetailOut, status_code=status.HTTP_201_CREATED)
def create_faculty(
    payload: FacultyCreate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> FacultyDetailOut:
    return service.create_faculty(db, payload, actor=current_user)


@router.get("/{staff_pk}", response_model=FacultyDetailOut, status_code=status.HTTP_200_OK)
def get_faculty_profile(
    staff_pk: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD, UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> FacultyDetailOut:
    return service.get_faculty_profile(db, staff_pk, actor=current_user)


@router.patch("/{staff_pk}", response_model=FacultyDetailOut, status_code=status.HTTP_200_OK)
def update_faculty(
    staff_pk: uuid.UUID,
    payload: FacultyUpdate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> FacultyDetailOut:
    return service.update_faculty(db, staff_pk, payload, actor=current_user)


@router.patch(
    "/{staff_pk}/status",
    response_model=FacultyDetailOut,
    status_code=status.HTTP_200_OK,
)
def toggle_faculty_status(
    staff_pk: uuid.UUID,
    payload: StatusToggleRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> FacultyDetailOut:
    return service.set_status(db, staff_pk, payload.is_active, actor=current_user)


@router.delete(
    "/{staff_pk}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_faculty(
    staff_pk: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_faculty(db, staff_pk, actor=current_user)
    return MessageResponse(message="Faculty profile deleted successfully.")
