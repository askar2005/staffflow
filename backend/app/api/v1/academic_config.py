import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.schedule_config import (
    AcademicConfigPreviewResponse,
    AcademicConfigResponse,
    AcademicConfigSaveRequest,
)
from app.services.schedule_config_service import ScheduleConfigService

router = APIRouter(prefix="/academic-config", tags=["Working Days & Periods"])
service = ScheduleConfigService()


@router.get("", response_model=AcademicConfigResponse, status_code=status.HTTP_200_OK)
def get_academic_config(
    academic_year_id: uuid.UUID | None = Query(default=None),
    semester_id: uuid.UUID | None = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AcademicConfigResponse:
    return service.get_config(
        db, academic_year_id=academic_year_id, semester_id=semester_id
    )


@router.put("", response_model=AcademicConfigResponse, status_code=status.HTTP_200_OK)
def save_academic_config(
    payload: AcademicConfigSaveRequest,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> AcademicConfigResponse:
    return service.save_config(db, payload, actor=current_user)


@router.get(
    "/preview",
    response_model=AcademicConfigPreviewResponse,
    status_code=status.HTTP_200_OK,
)
def preview_academic_config(
    academic_year_id: uuid.UUID | None = Query(default=None),
    semester_id: uuid.UUID | None = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AcademicConfigPreviewResponse:
    return service.get_preview(
        db, academic_year_id=academic_year_id, semester_id=semester_id
    )
