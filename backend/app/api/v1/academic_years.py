import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.academic_year import (
    AcademicYearCreate,
    AcademicYearOut,
    AcademicYearUpdate,
)
from app.schemas.common import MessageResponse
from app.services.academic_year_service import AcademicYearService

router = APIRouter(prefix="/academic-years", tags=["Academic Years"])
service = AcademicYearService()


@router.get("", response_model=list[AcademicYearOut], status_code=status.HTTP_200_OK)
def list_academic_years(
    search: str | None = Query(default=None, max_length=50),
    is_active: bool | None = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AcademicYearOut]:
    return service.list_academic_years(db, search=search, is_active=is_active)


@router.post("", response_model=AcademicYearOut, status_code=status.HTTP_201_CREATED)
def create_academic_year(
    payload: AcademicYearCreate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> AcademicYearOut:
    return service.create_academic_year(db, payload, actor=current_user)


@router.get("/{year_id}", response_model=AcademicYearOut, status_code=status.HTTP_200_OK)
def get_academic_year(
    year_id: uuid.UUID,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AcademicYearOut:
    return service.get_academic_year(db, year_id)


@router.put("/{year_id}", response_model=AcademicYearOut, status_code=status.HTTP_200_OK)
def update_academic_year(
    year_id: uuid.UUID,
    payload: AcademicYearUpdate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> AcademicYearOut:
    return service.update_academic_year(db, year_id, payload, actor=current_user)


@router.patch(
    "/{year_id}/activate",
    response_model=AcademicYearOut,
    status_code=status.HTTP_200_OK,
)
def activate_academic_year(
    year_id: uuid.UUID,
    mark_current: bool = Query(default=True),
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> AcademicYearOut:
    return service.activate_academic_year(
        db, year_id, actor=current_user, mark_current=mark_current
    )


@router.delete(
    "/{year_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_academic_year(
    year_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_academic_year(db, year_id, actor=current_user)
    return MessageResponse(message="Academic year deleted successfully.")
