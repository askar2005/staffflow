import asyncio
import logging
import uuid
from collections import defaultdict
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger("staffflow.websocket")


class WebSocketConnectionManager:
    """Tracks authenticated WebSocket connections per user_id for real-time notifications."""

    def __init__(self) -> None:
        self._connections: dict[uuid.UUID, set[WebSocket]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_event_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[user_id].add(websocket)
        logger.info("WebSocket connected for user_id=%s (total=%d)", user_id, len(self._connections[user_id]))

    def disconnect(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        conns = self._connections.get(user_id)
        if conns and websocket in conns:
            conns.discard(websocket)
        if conns is not None and len(conns) == 0:
            self._connections.pop(user_id, None)
        logger.info("WebSocket disconnected for user_id=%s", user_id)

    def has_active_connection(self, user_id: uuid.UUID) -> bool:
        return bool(self._connections.get(user_id))

    async def send_personal_json(self, user_id: uuid.UUID, payload: dict[str, Any]) -> bool:
        conns = list(self._connections.get(user_id, set()))
        if not conns:
            return False
        delivered = False
        stale: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(payload)
                delivered = True
            except Exception as exc:
                logger.warning("WebSocket send failed for user_id=%s: %s", user_id, exc)
                stale.append(ws)
        for ws in stale:
            self.disconnect(user_id, ws)
        return delivered

    def push_sync(self, user_id: uuid.UUID, payload: dict[str, Any]) -> bool:
        """Best-effort synchronous bridge to push a notification over active WebSockets."""
        if not self.has_active_connection(user_id):
            return False
        loop = self._loop
        if loop is None or loop.is_closed():
            return False
        try:
            future = asyncio.run_coroutine_threadsafe(
                self.send_personal_json(user_id, payload), loop
            )
            return bool(future.result(timeout=2.0))
        except Exception as exc:
            logger.debug("Sync WebSocket push skipped for user_id=%s: %s", user_id, exc)
            return False


ws_manager = WebSocketConnectionManager()
