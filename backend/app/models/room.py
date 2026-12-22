import enum
import uuid
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class RoomType(str, enum.Enum):
    CLASSROOM = "CLASSROOM"
    COMPUTER_LAB = "COMPUTER_LAB"
    ELECTRONICS_LAB = "ELECTRONICS_LAB"
    OTHER_LAB = "OTHER_LAB"


class Room(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "rooms"
    __table_args__ = (CheckConstraint("capacity > 0", name="room_capacity_positive"),)

    code: Mapped[str] = mapped_column(String(30), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    room_type: Mapped[RoomType] = mapped_column(
        Enum(RoomType, name="room_type_enum"),
        index=True,
        nullable=False,
    )
    building_name: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    floor: Mapped[str] = mapped_column(String(30), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    facilities: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    laboratory_details: Mapped["LaboratoryDetails | None"] = relationship(
        back_populates="room",
        uselist=False,
        cascade="all, delete-orphan",
    )


class LaboratoryDetails(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "laboratory_details"
    __table_args__ = (
        CheckConstraint("computer_count >= 0", name="lab_computer_count_non_negative"),
        CheckConstraint("max_student_capacity > 0", name="lab_max_capacity_positive"),
    )

    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    lab_type: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    computer_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    operating_systems: Mapped[str | None] = mapped_column(String(200), nullable=True)
    software_availability: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    internet_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    installed_tools: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    max_student_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    available_facilities: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    equipment_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    room: Mapped["Room"] = relationship(back_populates="laboratory_details")
    equipment_items: Mapped[list["LaboratoryEquipment"]] = relationship(
        back_populates="laboratory",
        cascade="all, delete-orphan",
        order_by="LaboratoryEquipment.equipment_name",
    )


class LaboratoryEquipment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "laboratory_equipment"
    __table_args__ = (CheckConstraint("quantity >= 1", name="equipment_quantity_positive"),)

    laboratory_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("laboratory_details.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    equipment_name: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    specification: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="WORKING", nullable=False)
    extra_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    laboratory: Mapped["LaboratoryDetails"] = relationship(back_populates="equipment_items")
