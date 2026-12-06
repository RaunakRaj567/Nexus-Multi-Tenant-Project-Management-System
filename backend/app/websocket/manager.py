import asyncio
import json
from collections import defaultdict
from typing import Any

from fastapi import WebSocket

from app.core.logging import logger
from app.core.redis_client import cache_client


class ConnectionManager:
    """Manages active WebSocket connections per project and fans out via Redis Pub/Sub when available."""

    def __init__(self) -> None:
        self._project_connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._user_connections: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, websocket: WebSocket, project_id: str, user_id: str) -> None:
        await websocket.accept()
        self._project_connections[project_id].add(websocket)
        self._user_connections[user_id].add(websocket)

    def disconnect(self, websocket: WebSocket, project_id: str, user_id: str) -> None:
        self._project_connections[project_id].discard(websocket)
        if not self._project_connections[project_id]:
            self._project_connections.pop(project_id, None)
        self._user_connections[user_id].discard(websocket)
        if not self._user_connections[user_id]:
            self._user_connections.pop(user_id, None)

    async def broadcast_to_project(self, project_id: str, event: dict[str, Any]) -> None:
        message = json.dumps(event, default=str)
        # Publish to Redis channel if available for multi-instance fan-out
        redis = await cache_client._get_redis()
        if redis:
            try:
                await redis.publish(f"nexus:project:{project_id}", message)
            except Exception as exc:
                logger.warning("redis_publish_failed", error=str(exc))

        # Deliver to local WebSocket connections
        dead: list[WebSocket] = []
        for ws in list(self._project_connections.get(project_id, set())):
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._project_connections[project_id].discard(ws)

    async def send_to_user(self, user_id: str, event: dict[str, Any]) -> None:
        message = json.dumps(event, default=str)
        dead: list[WebSocket] = []
        for ws in list(self._user_connections.get(user_id, set())):
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._user_connections[user_id].discard(ws)

    async def schedule_broadcast(self, project_id: str, event: dict[str, Any]) -> None:
        asyncio.create_task(self.broadcast_to_project(project_id, event))


ws_manager = ConnectionManager()
