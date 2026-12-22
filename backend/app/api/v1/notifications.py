import uuid

from fastapi import (
    APIRouter,
    Depends,
    Header,
    Query,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy.orm import Session

from app.api.v1.deps import require_roles
from app.core.database import SessionLocal, get_db
from app.core.security import decode_access_token
from app.models.user import User, UserRole
from app.repositories.user_repo import UserRepository
from app.schemas.leave_sub import NotificationOut, UnreadCountOut
from app.schemas.notification_system import (
    InstitutionNotificationPolicyOut,
    InstitutionNotificationPolicyUpdate,
    NotificationDetailOut,
    NotificationPageOut,
    NotificationPreferenceOut,
    NotificationPreferenceUpdate,
    PushSubscriptionCreate,
    PushSubscriptionOut,
    PushUnsubscribeRequest,
)
from app.services.notification_preferences import NotificationPreferenceService
from app.services.notification_service import NotificationService
from app.services.websocket_manager import ws_manager

router = APIRouter(prefix="/notifications", tags=["Notifications"])
service = NotificationService()
pref_service = NotificationPreferenceService()


@router.get("", response_model=list[NotificationOut], status_code=status.HTTP_200_OK)
def list_my_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> list[NotificationOut]:
    return service.list_my_notifications(
        db, current_user, unread_only=unread_only, limit=limit
    )


@router.get("/feed", response_model=NotificationPageOut, status_code=status.HTTP_200_OK)
def list_my_notifications_feed(
    unread_only: bool = Query(default=False),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> NotificationPageOut:
    return service.list_my_notifications_paginated(
        db,
        current_user,
        unread_only=unread_only,
        category=category,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/unread-count", response_model=UnreadCountOut, status_code=status.HTTP_200_OK)
def get_unread_count(
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> UnreadCountOut:
    return service.get_unread_count(db, current_user)


@router.get(
    "/preferences",
    response_model=NotificationPreferenceOut,
    status_code=status.HTTP_200_OK,
)
def get_my_preferences(
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> NotificationPreferenceOut:
    return pref_service.get_user_preferences_out(db, current_user.id)


@router.put(
    "/preferences",
    response_model=NotificationPreferenceOut,
    status_code=status.HTTP_200_OK,
)
def update_my_preferences(
    payload: NotificationPreferenceUpdate,
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> NotificationPreferenceOut:
    return pref_service.update_user_preferences(db, current_user.id, payload)


@router.get(
    "/policy",
    response_model=InstitutionNotificationPolicyOut,
    status_code=status.HTTP_200_OK,
)
def get_institution_policy(
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> InstitutionNotificationPolicyOut:
    return pref_service.get_policy_out(db)


@router.put(
    "/policy",
    response_model=InstitutionNotificationPolicyOut,
    status_code=status.HTTP_200_OK,
)
def update_institution_policy(
    payload: InstitutionNotificationPolicyUpdate,
    current_user: User = Depends(require_roles(UserRole.HOD)),
    db: Session = Depends(get_db),
) -> InstitutionNotificationPolicyOut:
    return pref_service.update_institution_policy(db, current_user, payload)


@router.get(
    "/push/subscriptions",
    response_model=list[PushSubscriptionOut],
    status_code=status.HTTP_200_OK,
)
def list_push_subscriptions(
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> list[PushSubscriptionOut]:
    return service.list_my_push_subscriptions(db, current_user)


@router.post(
    "/push/subscribe",
    response_model=PushSubscriptionOut,
    status_code=status.HTTP_201_CREATED,
)
def subscribe_push(
    payload: PushSubscriptionCreate,
    user_agent: str | None = Header(default=None),
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> PushSubscriptionOut:
    return service.register_push_subscription(
        db, current_user, payload, user_agent=user_agent
    )


@router.delete("/push/unsubscribe", status_code=status.HTTP_200_OK)
def unsubscribe_push(
    payload: PushUnsubscribeRequest,
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    return service.unsubscribe_push(db, current_user, payload.endpoint_or_token)


@router.post("/read-all", response_model=UnreadCountOut, status_code=status.HTTP_200_OK)
def mark_all_notifications_read(
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> UnreadCountOut:
    return service.mark_all_read(db, current_user)


@router.get(
    "/{notification_id}",
    response_model=NotificationDetailOut,
    status_code=status.HTTP_200_OK,
)
def get_notification_detail(
    notification_id: uuid.UUID,
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> NotificationDetailOut:
    return service.get_notification_detail(db, notification_id, current_user)


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationOut,
    status_code=status.HTTP_200_OK,
)
def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(
        require_roles(UserRole.HOD, UserRole.FACULTY, UserRole.STUDENT)
    ),
    db: Session = Depends(get_db),
) -> NotificationOut:
    return service.mark_read(db, notification_id, current_user)


@router.websocket("/ws")
async def notifications_websocket(
    websocket: WebSocket,
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> None:
    raw_token = token
    if not raw_token:
        auth_header = websocket.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            raw_token = auth_header[7:].strip()

    if not raw_token:
        await websocket.close(code=1008)
        return

    try:
        payload = decode_access_token(raw_token)
        user_id = uuid.UUID(str(payload.get("sub")))
    except Exception:
        await websocket.close(code=1008)
        return

    user = UserRepository().get_by_id(db, user_id)
    if user is None or not user.is_active:
        await websocket.close(code=1008)
        return
    unread = service.get_unread_count(db, user).unread_count

    await ws_manager.connect(user_id, websocket)
    try:
        await websocket.send_json({"event": "connected", "unread_count": unread})
        while True:
            msg = await websocket.receive_text()
            if msg.strip().lower() == "ping":
                await websocket.send_json({"event": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(user_id, websocket)
    except Exception:
        ws_manager.disconnect(user_id, websocket)
