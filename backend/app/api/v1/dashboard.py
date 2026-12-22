from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_roles
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.dashboard import (
    FacultyDashboardResponse,
    HodDashboardResponse,
    StudentDashboardResponse,
)
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])
service = DashboardService()


@router.get("/hod", response_model=HodDashboardResponse, status_code=status.HTTP_200_OK)
def get_hod_dashboard(
    _: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> HodDashboardResponse:
    return service.get_hod_dashboard(db)


@router.get(
    "/faculty",
    response_model=FacultyDashboardResponse,
    status_code=status.HTTP_200_OK,
)
def get_faculty_dashboard(
    current_user: User = Depends(require_roles(UserRole.FACULTY)),
    db: Session = Depends(get_db),
) -> FacultyDashboardResponse:
    return service.get_faculty_dashboard(db, current_user)


@router.get(
    "/student",
    response_model=StudentDashboardResponse,
    status_code=status.HTTP_200_OK,
)
def get_student_dashboard(
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> StudentDashboardResponse:
    return service.get_student_dashboard(db, current_user)
