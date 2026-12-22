import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.room import RoomType
from app.models.user import User, UserRole
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.room import (
    LaboratoryCreate,
    LaboratoryOut,
    LaboratoryUpdate,
    RoomCreate,
    RoomOut,
    RoomUpdate,
)
from app.services.room_service import RoomService

rooms_router = APIRouter(prefix="/rooms", tags=["Rooms"])
labs_router = APIRouter(prefix="/labs", tags=["Laboratories"])
service = RoomService()


@rooms_router.get("", response_model=PaginatedResponse[RoomOut], status_code=status.HTTP_200_OK)
def list_rooms(
    search: str | None = Query(default=None, max_length=100),
    room_type: RoomType | None = Query(default=None),
    building_name: str | None = Query(default=None, max_length=100),
    min_capacity: int | None = Query(default=None, ge=1),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[RoomOut]:
    return service.list_rooms(
        db,
        search=search,
        room_type=room_type,
        building_name=building_name,
        min_capacity=min_capacity,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )


@rooms_router.post("", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: RoomCreate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> RoomOut:
    return service.create_room(db, payload, actor=current_user)


@rooms_router.get("/{room_id}", response_model=RoomOut, status_code=status.HTTP_200_OK)
def get_room(
    room_id: uuid.UUID,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoomOut:
    return service.get_room(db, room_id)


@rooms_router.put("/{room_id}", response_model=RoomOut, status_code=status.HTTP_200_OK)
def update_room(
    room_id: uuid.UUID,
    payload: RoomUpdate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> RoomOut:
    return service.update_room(db, room_id, payload, actor=current_user)


@rooms_router.delete("/{room_id}", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def delete_room(
    room_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_room(db, room_id, actor=current_user)
    return MessageResponse(message="Room deleted successfully.")


@labs_router.get("", response_model=PaginatedResponse[LaboratoryOut], status_code=status.HTTP_200_OK)
def list_labs(
    search: str | None = Query(default=None, max_length=100),
    lab_type: str | None = Query(default=None, max_length=60),
    building_name: str | None = Query(default=None, max_length=100),
    min_capacity: int | None = Query(default=None, ge=1),
    facility: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[LaboratoryOut]:
    return service.list_labs(
        db,
        search=search,
        lab_type=lab_type,
        building_name=building_name,
        min_capacity=min_capacity,
        facility=facility,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )


@labs_router.post("", response_model=LaboratoryOut, status_code=status.HTTP_201_CREATED)
def create_lab(
    payload: LaboratoryCreate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> LaboratoryOut:
    return service.create_lab(db, payload, actor=current_user)


@labs_router.get("/{lab_id}", response_model=LaboratoryOut, status_code=status.HTTP_200_OK)
def get_lab(
    lab_id: uuid.UUID,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LaboratoryOut:
    return service.get_lab(db, lab_id)


@labs_router.put("/{lab_id}", response_model=LaboratoryOut, status_code=status.HTTP_200_OK)
def update_lab(
    lab_id: uuid.UUID,
    payload: LaboratoryUpdate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> LaboratoryOut:
    return service.update_lab(db, lab_id, payload, actor=current_user)


@labs_router.delete("/{lab_id}", response_model=MessageResponse, status_code=status.HTTP_200_OK)
def delete_lab(
    lab_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.delete_lab(db, lab_id, actor=current_user)
    return MessageResponse(message="Laboratory deleted successfully.")
