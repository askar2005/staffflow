import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.staff import Staff
    from app.models.student import Student
    from app.models.user import User


class Department(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "departments"

    code: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    hod_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    hod_user: Mapped["User | None"] = relationship(
        back_populates="headed_departments",
        foreign_keys=[hod_user_id],
    )
    staff_members: Mapped[list["Staff"]] = relationship(
        back_populates="department",
        passive_deletes=True,
    )
    students: Mapped[list["Student"]] = relationship(
        back_populates="department",
        passive_deletes=True,
    )
