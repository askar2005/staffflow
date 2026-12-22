from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthenticatedUserResponse,
    LoginRequest,
    PublicDepartmentOption,
    RegisterRequest,
    RegisterResponse,
    StudentAcademicPreviewResponse,
    TokenResponse,
)
from app.schemas.common import MessageResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])
auth_service = AuthService()


@router.get(
    "/departments",
    response_model=list[PublicDepartmentOption],
    status_code=status.HTTP_200_OK,
)
def list_registration_departments(
    db: Session = Depends(get_db),
) -> list[PublicDepartmentOption]:
    return auth_service.list_public_departments(db)


@router.get(
    "/student-academic-preview",
    response_model=StudentAcademicPreviewResponse,
    status_code=status.HTTP_200_OK,
)
def get_student_academic_preview(
    current_year: int = Query(default=1, ge=1, le=4),
    db: Session = Depends(get_db),
) -> StudentAcademicPreviewResponse:
    return auth_service.get_student_academic_preview(db, current_year)


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> RegisterResponse:
    ip_address = request.client.host if request.client else None
    return auth_service.register(db, payload, ip_address=ip_address)


@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    ip_address = request.client.host if request.client else None
    return auth_service.login(db, payload, ip_address=ip_address)


@router.post("/logout", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    ip_address = request.client.host if request.client else None
    auth_service.logout(db, current_user, ip_address=ip_address)
    return MessageResponse(message="Signed out successfully.")


@router.get("/me", response_model=AuthenticatedUserResponse, status_code=status.HTTP_200_OK)
def read_current_user(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuthenticatedUserResponse:
    return auth_service.get_current_profile(db, current_user)
