import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.subject import SubjectType
from app.models.user import User, UserRole
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.subject import SubjectCreate, SubjectOut, SubjectUpdate
from app.services.subject_service import SubjectService

router = APIRouter(prefix="/subjects", tags=["Subjects"])
service = SubjectService()


@router.get("", response_model=PaginatedResponse[SubjectOut], status_code=status.HTTP_200_OK)
def list_subjects(
    search: str | None = Query(default=None, max_length=100),
    department_id: uuid.UUID | None = Query(default=None),
    academic_year_id: uuid.UUID | None = Query(default=None),
    semester_id: uuid.UUID | None = Query(default=None),
    year_of_study: int | None = Query(default=None, ge=1, le=6),
    subject_type: SubjectType | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SubjectOut]:
    return service.list_subjects(
        db,
        search=search,
        department_id=department_id,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        year_of_study=year_of_study,
        subject_type=subject_type,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def create_subject(
    payload: SubjectCreate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> SubjectOut:
    return service.create_subject(db, payload, actor=current_user)


@router.get("/{subject_id}", response_model=SubjectOut, status_code=status.HTTP_200_OK)
def get_subject(
    subject_id: uuid.UUID,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubjectOut:
    return service.get_subject(db, subject_id)


@router.put("/{subject_id}", response_model=SubjectOut, status_code=status.HTTP_200_OK)
def update_subject(
    subject_id: uuid.UUID,
    payload: SubjectUpdate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> SubjectOut:
    return service.update_subject(db, subject_id, payload, actor=current_user)


@router.delete(
    "/{subject_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_subject(
    subject_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_subject(db, subject_id, actor=current_user)
    return MessageResponse(message="Subject deleted successfully.")
