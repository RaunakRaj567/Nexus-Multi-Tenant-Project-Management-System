import json
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import ActivityLog, Notification


async def record_activity(
    db: AsyncSession,
    workspace_id: str,
    actor_id: Optional[str],
    action: str,
    entity_type: str,
    entity_id: str,
    old_values: Optional[dict[str, Any]] = None,
    new_values: Optional[dict[str, Any]] = None,
) -> ActivityLog:
    log = ActivityLog(
        workspace_id=workspace_id,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        old_values=json.dumps(old_values, default=str) if old_values is not None else None,
        new_values=json.dumps(new_values, default=str) if new_values is not None else None,
    )
    db.add(log)
    return log


async def create_notification(
    db: AsyncSession,
    user_id: str,
    event_type: str,
    title: str,
    message: str,
    workspace_id: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
) -> Notification:
    notif = Notification(
        workspace_id=workspace_id,
        user_id=user_id,
        event_type=event_type,
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=entity_id,
    )
    db.add(notif)
    return notif
