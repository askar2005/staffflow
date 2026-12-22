import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_roles
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.faculty import StatusToggleRequest
from app.schemas.student import (
    StudentCreate,
    StudentCsvImportRequest,
    StudentCsvImportResponse,
    StudentOut,
    StudentUpdate,
)
from app.services.student_service import StudentService

router = APIRouter(prefix="/students", tags=["Students"])
service = StudentService()


@router.get("", response_model=PaginatedResponse[StudentOut], status_code=status.HTTP_200_OK)
def list_students(
    search: str | None = Query(default=None, max_length=100),
    department_id: uuid.UUID | None = Query(default=None),
    academic_year_id: uuid.UUID | None = Query(default=None),
    semester_id: uuid.UUID | None = Query(default=None),
    current_year: int | None = Query(default=None, ge=1, le=6),
    section: str | None = Query(default=None, max_length=10),
    batch_academic_year: str | None = Query(default=None, max_length=20),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StudentOut]:
    return service.list_students(
        db,
        search=search,
        department_id=department_id,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        current_year=current_year,
        section=section,
        batch_academic_year=batch_academic_year,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def create_student(
    payload: StudentCreate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> StudentOut:
    return service.create_student(db, payload, actor=current_user)


@router.post(
    "/import-csv",
    response_model=StudentCsvImportResponse,
    status_code=status.HTTP_200_OK,
)
def import_students_csv(
    payload: StudentCsvImportRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> StudentCsvImportResponse:
    return service.import_csv(db, payload, actor=current_user)


@router.get("/{student_pk}", response_model=StudentOut, status_code=status.HTTP_200_OK)
def get_student_profile(
    student_pk: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD, UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentOut:
    return service.get_student_profile(db, student_pk, actor=current_user)


@router.patch("/{student_pk}", response_model=StudentOut, status_code=status.HTTP_200_OK)
def update_student(
    student_pk: uuid.UUID,
    payload: StudentUpdate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> StudentOut:
    return service.update_student(db, student_pk, payload, actor=current_user)


@router.patch(
    "/{student_pk}/status",
    response_model=StudentOut,
    status_code=status.HTTP_200_OK,
)
def toggle_student_status(
    student_pk: uuid.UUID,
    payload: StatusToggleRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> StudentOut:
    return service.set_status(db, student_pk, payload.is_active, actor=current_user)


@router.delete(
    "/{student_pk}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_student(
    student_pk: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_student(db, student_pk, actor=current_user)
    return MessageResponse(message="Student profile deleted successfully.")
