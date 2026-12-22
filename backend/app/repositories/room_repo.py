import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.room import LaboratoryDetails, Room, RoomType


class RoomRepository:
    def get_room_by_id(self, db: Session, room_id: uuid.UUID) -> Room | None:
        stmt = (
            select(Room)
            .where(Room.id == room_id)
            .options(joinedload(Room.laboratory_details))
        )
        return db.scalar(stmt)

    def get_room_by_code(self, db: Session, code: str) -> Room | None:
        stmt = select(Room).where(func.upper(Room.code) == code.strip().upper())
        return db.scalar(stmt)

    def list_rooms_paginated(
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
    ) -> tuple[list[Room], int]:
        filters = []
        if search and search.strip():
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Room.code.ilike(term),
                    Room.name.ilike(term),
                    Room.building_name.ilike(term),
                )
            )
        if room_type is not None:
            filters.append(Room.room_type == room_type)
        if building_name and building_name.strip():
            filters.append(Room.building_name.ilike(f"%{building_name.strip()}%"))
        if min_capacity is not None:
            filters.append(Room.capacity >= min_capacity)
        if is_active is not None:
            filters.append(Room.is_active.is_(is_active))

        total_stmt = select(func.count(Room.id))
        if filters:
            total_stmt = total_stmt.where(*filters)
        total = int(db.scalar(total_stmt) or 0)

        stmt = (
            select(Room)
            .options(joinedload(Room.laboratory_details))
            .where(*filters)
            .order_by(Room.code.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(db.scalars(stmt).all()), total

    def get_lab_by_id(self, db: Session, lab_or_room_id: uuid.UUID) -> LaboratoryDetails | None:
        stmt = (
            select(LaboratoryDetails)
            .where(
                or_(
                    LaboratoryDetails.id == lab_or_room_id,
                    LaboratoryDetails.room_id == lab_or_room_id,
                )
            )
            .options(
                joinedload(LaboratoryDetails.room),
                selectinload(LaboratoryDetails.equipment_items),
            )
        )
        return db.scalar(stmt)

    def list_labs_paginated(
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
    ) -> tuple[list[LaboratoryDetails], int]:
        stmt = select(LaboratoryDetails).join(Room, LaboratoryDetails.room_id == Room.id)
        count_stmt = select(func.count(LaboratoryDetails.id)).join(
            Room, LaboratoryDetails.room_id == Room.id
        )

        filters = []
        if search and search.strip():
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Room.code.ilike(term),
                    Room.name.ilike(term),
                    Room.building_name.ilike(term),
                    LaboratoryDetails.lab_type.ilike(term),
                    LaboratoryDetails.operating_systems.ilike(term),
                )
            )
        if lab_type and lab_type.strip():
            filters.append(LaboratoryDetails.lab_type.ilike(f"%{lab_type.strip()}%"))
        if building_name and building_name.strip():
            filters.append(Room.building_name.ilike(f"%{building_name.strip()}%"))
        if min_capacity is not None:
            filters.append(LaboratoryDetails.max_student_capacity >= min_capacity)
        if is_active is not None:
            filters.append(LaboratoryDetails.is_active.is_(is_active))

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        if facility and facility.strip():
            # Fetch matching set then filter JSON list cleanly across SQLite & PostgreSQL
            all_rows = list(
                db.scalars(
                    stmt.options(
                        joinedload(LaboratoryDetails.room),
                        selectinload(LaboratoryDetails.equipment_items),
                    ).order_by(Room.code.asc())
                ).all()
            )
            needle = facility.strip().lower()
            filtered = [
                lab
                for lab in all_rows
                if any(
                    needle in str(item).lower()
                    for item in (
                        (lab.available_facilities or [])
                        + (lab.software_availability or [])
                        + (lab.installed_tools or [])
                    )
                )
            ]
            total = len(filtered)
            start = (page - 1) * page_size
            return filtered[start : start + page_size], total

        total = int(db.scalar(count_stmt) or 0)
        stmt = (
            stmt.options(
                joinedload(LaboratoryDetails.room),
                selectinload(LaboratoryDetails.equipment_items),
            )
            .order_by(Room.code.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(db.scalars(stmt).all()), total
