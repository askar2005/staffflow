import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.faculty import StatusToggleRequest
from app.schemas.section import SectionCreate, SectionOut, SectionUpdate
from app.services.section_service import SectionService

router = APIRouter(prefix="/sections", tags=["Sections"])
service = SectionService()


@router.get("", response_model=PaginatedResponse[SectionOut], status_code=status.HTTP_200_OK)
def list_sections(
    search: str | None = Query(default=None, max_length=20),
    department_id: uuid.UUID | None = Query(default=None),
    academic_year_id: uuid.UUID | None = Query(default=None),
    semester_id: uuid.UUID | None = Query(default=None),
    year_of_study: int | None = Query(default=None, ge=1, le=6),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SectionOut]:
    return service.list_sections(
        db,
        search=search,
        department_id=department_id,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        year_of_study=year_of_study,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=SectionOut, status_code=status.HTTP_201_CREATED)
def create_section(
    payload: SectionCreate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> SectionOut:
    return service.create_section(db, payload, actor=current_user)


@router.get("/{section_id}", response_model=SectionOut, status_code=status.HTTP_200_OK)
def get_section(
    section_id: uuid.UUID,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SectionOut:
    return service.get_section(db, section_id)


@router.put("/{section_id}", response_model=SectionOut, status_code=status.HTTP_200_OK)
def update_section(
    section_id: uuid.UUID,
    payload: SectionUpdate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> SectionOut:
    return service.update_section(db, section_id, payload, actor=current_user)


@router.patch(
    "/{section_id}/status",
    response_model=SectionOut,
    status_code=status.HTTP_200_OK,
)
def toggle_section_status(
    section_id: uuid.UUID,
    payload: StatusToggleRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> SectionOut:
    return service.set_status(db, section_id, payload.is_active, actor=current_user)


@router.delete(
    "/{section_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_section(
    section_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_section(db, section_id, actor=current_user)
    return MessageResponse(message="Section deleted successfully.")
