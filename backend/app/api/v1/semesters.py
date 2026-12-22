import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.academic_year import SemesterCreate, SemesterOut, SemesterUpdate
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services.academic_year_service import AcademicYearService

router = APIRouter(prefix="/semesters", tags=["Semesters"])
service = AcademicYearService()


@router.get("", response_model=PaginatedResponse[SemesterOut], status_code=status.HTTP_200_OK)
def list_semesters(
    academic_year_id: uuid.UUID | None = Query(default=None),
    search: str | None = Query(default=None, max_length=60),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SemesterOut]:
    return service.list_semesters(
        db,
        academic_year_id=academic_year_id,
        search=search,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=SemesterOut, status_code=status.HTTP_201_CREATED)
def create_semester(
    payload: SemesterCreate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> SemesterOut:
    return service.create_semester(db, payload, actor=current_user)


@router.get("/{semester_id}", response_model=SemesterOut, status_code=status.HTTP_200_OK)
def get_semester(
    semester_id: uuid.UUID,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SemesterOut:
    return service.get_semester(db, semester_id)


@router.put("/{semester_id}", response_model=SemesterOut, status_code=status.HTTP_200_OK)
def update_semester(
    semester_id: uuid.UUID,
    payload: SemesterUpdate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> SemesterOut:
    return service.update_semester(db, semester_id, payload, actor=current_user)


@router.delete(
    "/{semester_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_semester(
    semester_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_semester(db, semester_id, actor=current_user)
    return MessageResponse(message="Semester deleted successfully.")
