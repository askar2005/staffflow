import uuid
from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.models.user import User, UserRole
from app.repositories.user_repo import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Authentication credentials were not provided.")

    try:
        payload = decode_access_token(credentials.credentials)
        subject = payload.get("sub")
        user_id = uuid.UUID(str(subject))
    except (ValueError, TypeError) as exc:
        raise UnauthorizedError("Invalid or expired authentication token.") from exc

    user = UserRepository().get_by_id(db, user_id)
    if user is None:
        raise UnauthorizedError("User account no longer exists.")
    if not user.is_active:
        raise ForbiddenError("Account has been deactivated.")
    return user


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    def role_guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            expected = ", ".join(r.value for r in allowed_roles)
            raise ForbiddenError(
                f"Permission denied: requires {expected} role (currently signed in as {current_user.role.value})."
            )
        return current_user

    return role_guard
