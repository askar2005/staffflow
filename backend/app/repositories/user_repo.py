import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.staff import Staff
from app.models.student import Student
from app.models.user import User, UserRole


class UserRepository:
    def get_by_id(self, db: Session, user_id: uuid.UUID) -> User | None:
        return db.get(User, user_id)

    def get_by_email(self, db: Session, email: str) -> User | None:
        stmt = select(User).where(User.email == email.strip().lower())
        return db.scalar(stmt)

    def get_with_profiles(self, db: Session, user_id: uuid.UUID) -> User | None:
        stmt = (
            select(User)
            .where(User.id == user_id)
            .options(
                joinedload(User.staff_profile).joinedload(Staff.department),
                joinedload(User.staff_profile).joinedload(Staff.qualifications),
                joinedload(User.staff_profile).joinedload(Staff.subject_eligibilities),
                joinedload(User.student_profile).joinedload(Student.department),
                joinedload(User.student_profile).joinedload(Student.academic_year),
                joinedload(User.student_profile).joinedload(Student.semester),
            )
        )
        return db.scalar(stmt)

    def list_by_role(self, db: Session, role: UserRole, only_active: bool = True) -> list[User]:
        stmt = select(User).where(User.role == role)
        if only_active:
            stmt = stmt.where(User.is_active.is_(True))
        stmt = stmt.order_by(User.full_name.asc())
        return list(db.scalars(stmt).all())

    def create(
        self,
        db: Session,
        *,
        email: str,
        full_name: str,
        password_hash: str,
        role: UserRole,
        is_active: bool = True,
    ) -> User:
        user = User(
            email=email.strip().lower(),
            full_name=full_name.strip(),
            password_hash=password_hash,
            role=role,
            is_active=is_active,
        )
        db.add(user)
        db.flush()
        return user

    def touch_last_login(self, db: Session, user: User) -> None:
        user.last_login_at = datetime.now(UTC)
        db.flush()
