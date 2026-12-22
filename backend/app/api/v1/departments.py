import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.department import (
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    HodCandidateOut,
)
from app.services.department_service import DepartmentService

router = APIRouter(prefix="/departments", tags=["Departments"])
service = DepartmentService()


@router.get("", response_model=PaginatedResponse[DepartmentOut], status_code=status.HTTP_200_OK)
def list_departments(
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[DepartmentOut]:
    return service.list_departments(
        db,
        search=search,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/hod-candidates",
    response_model=list[HodCandidateOut],
    status_code=status.HTTP_200_OK,
)
def list_hod_candidates(
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> list[HodCandidateOut]:
    return service.list_hod_candidates(db)


@router.post("", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> DepartmentOut:
    return service.create_department(db, payload, actor=current_user)


@router.get("/{department_id}", response_model=DepartmentOut, status_code=status.HTTP_200_OK)
def get_department(
    department_id: uuid.UUID,
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> DepartmentOut:
    return service.get_department(db, department_id)


@router.patch("/{department_id}", response_model=DepartmentOut, status_code=status.HTTP_200_OK)
def update_department(
    department_id: uuid.UUID,
    payload: DepartmentUpdate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> DepartmentOut:
    return service.update_department(db, department_id, payload, actor=current_user)


@router.delete(
    "/{department_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_department(
    department_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_department(db, department_id, actor=current_user)
    return MessageResponse(message="Department deleted successfully.")
