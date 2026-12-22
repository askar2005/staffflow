import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.leave_sub import LeaveAffectedSession, SubstituteAssignment
from app.models.room import LaboratoryDetails, LaboratoryEquipment, Room, RoomType
from app.models.subject import SubjectLabConfiguration
from app.models.timetable import TimetableSession
from app.models.user import User
from app.repositories.audit_log_repo import AuditLogRepository
from app.repositories.room_repo import RoomRepository
from app.schemas.common import PaginatedResponse
from app.schemas.room import (
    LaboratoryCreate,
    LaboratoryEquipmentOut,
    LaboratoryOut,
    LaboratoryUpdate,
    RoomCreate,
    RoomOut,
    RoomUpdate,
)


class RoomService:
    def __init__(self) -> None:
        self.repo = RoomRepository()
        self.audit_repo = AuditLogRepository()

    def _to_room_out(self, room: Room) -> RoomOut:
        return RoomOut(
            id=room.id,
            code=room.code,
            name=room.name,
            room_type=room.room_type,
            building_name=room.building_name,
            floor=room.floor,
            capacity=room.capacity,
            facilities=room.facilities,
            description=room.description,
            is_active=room.is_active,
            has_lab_details=room.laboratory_details is not None,
            created_at=room.created_at,
            updated_at=room.updated_at,
        )

    def _to_lab_out(self, lab: LaboratoryDetails) -> LaboratoryOut:
        return LaboratoryOut(
            id=lab.id,
            room_id=lab.room_id,
            code=lab.room.code,
            name=lab.room.name,
            room_type=lab.room.room_type,
            building_name=lab.room.building_name,
            floor=lab.room.floor,
            lab_type=lab.lab_type,
            computer_count=lab.computer_count,
            operating_systems=lab.operating_systems,
            software_availability=lab.software_availability,
            internet_available=lab.internet_available,
            installed_tools=lab.installed_tools,
            max_student_capacity=lab.max_student_capacity,
            available_facilities=lab.available_facilities,
            equipment_details=lab.equipment_details,
            description=lab.room.description,
            is_active=lab.is_active and lab.room.is_active,
            equipment_items=[
                LaboratoryEquipmentOut.model_validate(item)
                for item in lab.equipment_items
            ],
            created_at=lab.created_at,
            updated_at=lab.updated_at,
        )

    # Rooms
    def list_rooms(
        self,
        db: Session,
        *,
        search: str | None = None,
        room_type: RoomType | None = None,
        building_name: str | None = None,
        min_capacity: int | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> PaginatedResponse[RoomOut]:
        items, total = self.repo.list_rooms_paginated(
            db,
            search=search,
            room_type=room_type,
            building_name=building_name,
            min_capacity=min_capacity,
            is_active=is_active,
            page=page,
            page_size=page_size,
        )
        return PaginatedResponse.create(
            items=[self._to_room_out(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_room(self, db: Session, room_id: uuid.UUID) -> RoomOut:
        room = self.repo.get_room_by_id(db, room_id)
        if room is None:
            raise NotFoundError("Room not found.")
        return self._to_room_out(room)

    def create_room(self, db: Session, payload: RoomCreate, actor: User) -> RoomOut:
        if self.repo.get_room_by_code(db, payload.code) is not None:
            raise ConflictError(f"Room code '{payload.code}' already exists.")

        room = Room(
            code=payload.code,
            name=payload.name.strip(),
            room_type=payload.room_type,
            building_name=payload.building_name.strip(),
            floor=payload.floor.strip(),
            capacity=payload.capacity,
            facilities=[f.strip() for f in payload.facilities if f.strip()],
            description=payload.description.strip() if payload.description else None,
            is_active=payload.is_active,
        )
        db.add(room)
        db.flush()

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="ROOM_CREATED",
            entity_type="room",
            entity_id=str(room.id),
            summary=f"Created {room.room_type.value} {room.code} ({room.name}, capacity {room.capacity})",
            details={"code": room.code, "room_type": room.room_type.value},
        )
        db.commit()
        return self.get_room(db, room.id)

    def update_room(
        self,
        db: Session,
        room_id: uuid.UUID,
        payload: RoomUpdate,
        actor: User,
    ) -> RoomOut:
        room = self.repo.get_room_by_id(db, room_id)
        if room is None:
            raise NotFoundError("Room not found.")

        updates = payload.model_dump(exclude_unset=True)
        if "code" in updates and updates["code"] is not None:
            existing = self.repo.get_room_by_code(db, updates["code"])
            if existing is not None and existing.id != room.id:
                raise ConflictError(f"Room code '{updates['code']}' already exists.")
            room.code = updates["code"]

        if "name" in updates and updates["name"] is not None:
            room.name = updates["name"].strip()
        if "room_type" in updates and updates["room_type"] is not None:
            room.room_type = updates["room_type"]
        if "building_name" in updates and updates["building_name"] is not None:
            room.building_name = updates["building_name"].strip()
        if "floor" in updates and updates["floor"] is not None:
            room.floor = updates["floor"].strip()
        if "capacity" in updates and updates["capacity"] is not None:
            room.capacity = updates["capacity"]
            if room.laboratory_details is not None:
                room.laboratory_details.max_student_capacity = updates["capacity"]
        if "facilities" in updates and updates["facilities"] is not None:
            room.facilities = [f.strip() for f in updates["facilities"] if f.strip()]
        if "description" in updates:
            room.description = (
                updates["description"].strip() if updates["description"] else None
            )
        if "is_active" in updates and updates["is_active"] is not None:
            room.is_active = updates["is_active"]
            if room.laboratory_details is not None:
                room.laboratory_details.is_active = updates["is_active"]

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="ROOM_UPDATED",
            entity_type="room",
            entity_id=str(room.id),
            summary=f"Updated room {room.code} ({room.name})",
            details={"updated_fields": list(updates.keys())},
        )
        db.commit()
        return self.get_room(db, room.id)

    def _check_room_delete_safety(self, db: Session, room: Room) -> None:
        tt_count = int(
            db.scalar(
                select(func.count(TimetableSession.id)).where(
                    TimetableSession.room_id == room.id
                )
            )
            or 0
        )
        leave_sub_count = int(
            db.scalar(
                select(func.count(LeaveAffectedSession.id)).where(
                    LeaveAffectedSession.room_id == room.id
                )
            )
            or 0
        ) + int(
            db.scalar(
                select(func.count(SubstituteAssignment.id)).where(
                    SubstituteAssignment.room_id == room.id
                )
            )
            or 0
        )
        if tt_count > 0 or leave_sub_count > 0:
            raise ConflictError(
                f"Cannot delete '{room.code}' because {tt_count} timetable session(s) and "
                f"{leave_sub_count} substitution record(s) reference it. Deactivate/archive it instead."
            )

        if room.room_type != RoomType.CLASSROOM:
            # Ensure we don't delete the only active lab of a type required by active lab subjects
            other_active_labs = int(
                db.scalar(
                    select(func.count(Room.id)).where(
                        Room.room_type == room.room_type,
                        Room.is_active.is_(True),
                        Room.id != room.id,
                    )
                )
                or 0
            )
            dependent_subjects = int(
                db.scalar(
                    select(func.count(SubjectLabConfiguration.id)).where(
                        SubjectLabConfiguration.required_lab_type == room.room_type
                    )
                )
                or 0
            )
            if dependent_subjects > 0 and other_active_labs == 0:
                raise ConflictError(
                    f"Cannot delete '{room.code}' because {dependent_subjects} lab subject(s) require an active {room.room_type.value}."
                )

    def delete_room(self, db: Session, room_id: uuid.UUID, actor: User) -> None:
        room = self.repo.get_room_by_id(db, room_id)
        if room is None:
            raise NotFoundError("Room not found.")

        self._check_room_delete_safety(db, room)
        code = room.code
        db.delete(room)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="ROOM_DELETED",
            entity_type="room",
            entity_id=str(room_id),
            summary=f"Deleted room {code}",
        )
        db.commit()

    # Laboratories
    def list_labs(
        self,
        db: Session,
        *,
        search: str | None = None,
        lab_type: str | None = None,
        building_name: str | None = None,
        min_capacity: int | None = None,
        facility: str | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> PaginatedResponse[LaboratoryOut]:
        items, total = self.repo.list_labs_paginated(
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
        return PaginatedResponse.create(
            items=[self._to_lab_out(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_lab(self, db: Session, lab_id: uuid.UUID) -> LaboratoryOut:
        lab = self.repo.get_lab_by_id(db, lab_id)
        if lab is None:
            raise NotFoundError("Laboratory not found.")
        return self._to_lab_out(lab)

    def create_lab(
        self, db: Session, payload: LaboratoryCreate, actor: User
    ) -> LaboratoryOut:
        if self.repo.get_room_by_code(db, payload.code) is not None:
            raise ConflictError(f"Room/Lab code '{payload.code}' already exists.")

        room = Room(
            code=payload.code,
            name=payload.name.strip(),
            room_type=payload.room_type,
            building_name=payload.building_name.strip(),
            floor=payload.floor.strip(),
            capacity=payload.max_student_capacity,
            facilities=[f.strip() for f in payload.available_facilities if f.strip()],
            description=payload.description.strip() if payload.description else None,
            is_active=payload.is_active,
        )
        db.add(room)
        db.flush()

        lab = LaboratoryDetails(
            room_id=room.id,
            lab_type=payload.lab_type.strip(),
            computer_count=payload.computer_count,
            operating_systems=(
                payload.operating_systems.strip() if payload.operating_systems else None
            ),
            software_availability=[
                s.strip() for s in payload.software_availability if s.strip()
            ],
            internet_available=payload.internet_available,
            installed_tools=[t.strip() for t in payload.installed_tools if t.strip()],
            max_student_capacity=payload.max_student_capacity,
            available_facilities=[
                f.strip() for f in payload.available_facilities if f.strip()
            ],
            equipment_details=(
                payload.equipment_details.strip() if payload.equipment_details else None
            ),
            is_active=payload.is_active,
        )
        db.add(lab)
        db.flush()

        for eq in payload.equipment_items:
            db.add(
                LaboratoryEquipment(
                    laboratory_id=lab.id,
                    equipment_name=eq.equipment_name.strip(),
                    quantity=eq.quantity,
                    specification=eq.specification.strip() if eq.specification else None,
                    status=eq.status.strip().upper(),
                )
            )

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="LAB_CREATED",
            entity_type="laboratory",
            entity_id=str(lab.id),
            summary=f"Created laboratory {room.code} — {room.name} (capacity {lab.max_student_capacity})",
            details={"code": room.code, "lab_type": lab.lab_type},
        )
        db.commit()
        return self.get_lab(db, lab.id)

    def update_lab(
        self,
        db: Session,
        lab_id: uuid.UUID,
        payload: LaboratoryUpdate,
        actor: User,
    ) -> LaboratoryOut:
        lab = self.repo.get_lab_by_id(db, lab_id)
        if lab is None:
            raise NotFoundError("Laboratory not found.")
        room = lab.room

        updates = payload.model_dump(exclude_unset=True)
        if "code" in updates and updates["code"] is not None:
            existing = self.repo.get_room_by_code(db, updates["code"])
            if existing is not None and existing.id != room.id:
                raise ConflictError(f"Room/Lab code '{updates['code']}' already exists.")
            room.code = updates["code"]

        if "name" in updates and updates["name"] is not None:
            room.name = updates["name"].strip()
        if "room_type" in updates and updates["room_type"] is not None:
            room.room_type = updates["room_type"]
        if "building_name" in updates and updates["building_name"] is not None:
            room.building_name = updates["building_name"].strip()
        if "floor" in updates and updates["floor"] is not None:
            room.floor = updates["floor"].strip()
        if "description" in updates:
            room.description = (
                updates["description"].strip() if updates["description"] else None
            )

        if "lab_type" in updates and updates["lab_type"] is not None:
            lab.lab_type = updates["lab_type"].strip()
        if "computer_count" in updates and updates["computer_count"] is not None:
            lab.computer_count = updates["computer_count"]
        if "operating_systems" in updates:
            lab.operating_systems = (
                updates["operating_systems"].strip()
                if updates["operating_systems"]
                else None
            )
        if "software_availability" in updates and updates["software_availability"] is not None:
            lab.software_availability = [
                s.strip() for s in updates["software_availability"] if s.strip()
            ]
        if "internet_available" in updates and updates["internet_available"] is not None:
            lab.internet_available = updates["internet_available"]
        if "installed_tools" in updates and updates["installed_tools"] is not None:
            lab.installed_tools = [
                t.strip() for t in updates["installed_tools"] if t.strip()
            ]
        if "max_student_capacity" in updates and updates["max_student_capacity"] is not None:
            lab.max_student_capacity = updates["max_student_capacity"]
            room.capacity = updates["max_student_capacity"]
        if "available_facilities" in updates and updates["available_facilities"] is not None:
            cleaned = [f.strip() for f in updates["available_facilities"] if f.strip()]
            lab.available_facilities = cleaned
            room.facilities = cleaned
        if "equipment_details" in updates:
            lab.equipment_details = (
                updates["equipment_details"].strip()
                if updates["equipment_details"]
                else None
            )
        if "is_active" in updates and updates["is_active"] is not None:
            lab.is_active = updates["is_active"]
            room.is_active = updates["is_active"]

        if payload.equipment_items is not None:
            lab.equipment_items.clear()
            db.flush()
            for eq in payload.equipment_items:
                lab.equipment_items.append(
                    LaboratoryEquipment(
                        equipment_name=eq.equipment_name.strip(),
                        quantity=eq.quantity,
                        specification=eq.specification.strip() if eq.specification else None,
                        status=eq.status.strip().upper(),
                    )
                )

        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="LAB_UPDATED",
            entity_type="laboratory",
            entity_id=str(lab.id),
            summary=f"Updated laboratory {room.code} — {room.name}",
            details={"updated_fields": list(updates.keys())},
        )
        db.commit()
        return self.get_lab(db, lab.id)

    def delete_lab(self, db: Session, lab_id: uuid.UUID, actor: User) -> None:
        lab = self.repo.get_lab_by_id(db, lab_id)
        if lab is None:
            raise NotFoundError("Laboratory not found.")
        room = lab.room
        self._check_room_delete_safety(db, room)
        code = room.code
        db.delete(room)
        self.audit_repo.create(
            db,
            actor_user_id=actor.id,
            action="LAB_DELETED",
            entity_type="laboratory",
            entity_id=str(lab_id),
            summary=f"Deleted laboratory {code}",
        )
        db.commit()
