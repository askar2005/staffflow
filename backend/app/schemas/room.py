import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.room import RoomType


class LaboratoryEquipmentInput(BaseModel):
    equipment_name: str = Field(..., min_length=2, max_length=120)
    quantity: int = Field(default=1, ge=1, le=500)
    specification: str | None = Field(default=None, max_length=255)
    status: str = Field(default="WORKING", min_length=2, max_length=30)


class LaboratoryEquipmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    equipment_name: str
    quantity: int
    specification: str | None = None
    status: str


class RoomCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=30)
    name: str = Field(..., min_length=2, max_length=120)
    room_type: RoomType = RoomType.CLASSROOM
    building_name: str = Field(..., min_length=1, max_length=100)
    floor: str = Field(..., min_length=1, max_length=30)
    capacity: int = Field(..., ge=1, le=1000)
    facilities: list[str] = []
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()


class RoomUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=30)
    name: str | None = Field(default=None, min_length=2, max_length=120)
    room_type: RoomType | None = None
    building_name: str | None = Field(default=None, min_length=1, max_length=100)
    floor: str | None = Field(default=None, min_length=1, max_length=30)
    capacity: int | None = Field(default=None, ge=1, le=1000)
    facilities: list[str] | None = None
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    room_type: RoomType
    building_name: str
    floor: str
    capacity: int
    facilities: list[str] | None = None
    description: str | None = None
    is_active: bool
    has_lab_details: bool = False
    created_at: datetime
    updated_at: datetime


class LaboratoryCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=30)
    name: str = Field(..., min_length=2, max_length=120)
    room_type: RoomType = RoomType.COMPUTER_LAB
    building_name: str = Field(..., min_length=1, max_length=100)
    floor: str = Field(..., min_length=1, max_length=30)
    lab_type: str = Field(..., min_length=2, max_length=60)
    computer_count: int = Field(default=0, ge=0, le=500)
    operating_systems: str | None = Field(default=None, max_length=200)
    software_availability: list[str] = []
    internet_available: bool = True
    installed_tools: list[str] = []
    max_student_capacity: int = Field(..., ge=1, le=1000)
    available_facilities: list[str] = []
    equipment_details: str | None = Field(default=None, max_length=1000)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool = True
    equipment_items: list[LaboratoryEquipmentInput] = []

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("room_type")
    @classmethod
    def validate_lab_room_type(cls, value: RoomType) -> RoomType:
        if value == RoomType.CLASSROOM:
            raise ValueError("Laboratory room_type cannot be CLASSROOM.")
        return value


class LaboratoryUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=30)
    name: str | None = Field(default=None, min_length=2, max_length=120)
    room_type: RoomType | None = None
    building_name: str | None = Field(default=None, min_length=1, max_length=100)
    floor: str | None = Field(default=None, min_length=1, max_length=30)
    lab_type: str | None = Field(default=None, min_length=2, max_length=60)
    computer_count: int | None = Field(default=None, ge=0, le=500)
    operating_systems: str | None = Field(default=None, max_length=200)
    software_availability: list[str] | None = None
    internet_available: bool | None = None
    installed_tools: list[str] | None = None
    max_student_capacity: int | None = Field(default=None, ge=1, le=1000)
    available_facilities: list[str] | None = None
    equipment_details: str | None = Field(default=None, max_length=1000)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None
    equipment_items: list[LaboratoryEquipmentInput] | None = None

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None

    @field_validator("room_type")
    @classmethod
    def validate_lab_room_type(cls, value: RoomType | None) -> RoomType | None:
        if value == RoomType.CLASSROOM:
            raise ValueError("Laboratory room_type cannot be CLASSROOM.")
        return value


class LaboratoryOut(BaseModel):
    id: uuid.UUID
    room_id: uuid.UUID
    code: str
    name: str
    room_type: RoomType
    building_name: str
    floor: str
    lab_type: str
    computer_count: int
    operating_systems: str | None = None
    software_availability: list[str] | None = None
    internet_available: bool
    installed_tools: list[str] | None = None
    max_student_capacity: int
    available_facilities: list[str] | None = None
    equipment_details: str | None = None
    description: str | None = None
    is_active: bool
    equipment_items: list[LaboratoryEquipmentOut] = []
    created_at: datetime
    updated_at: datetime
