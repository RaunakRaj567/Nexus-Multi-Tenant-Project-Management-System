from enum import Enum
from typing import Any


class EventType(str, Enum):
    TASK_CREATED = "task.created"
    TASK_UPDATED = "task.updated"
    TASK_DELETED = "task.deleted"
    TASK_ASSIGNED = "task.assigned"
    TASK_STATUS_CHANGED = "task.status_changed"
    COMMENT_CREATED = "comment.created"
    MEMBER_JOINED = "member.joined"
    NOTIFICATION_CREATED = "notification.created"


def build_event(
    event: EventType,
    workspace_id: str,
    project_id: str | None = None,
    task_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "event": event.value,
        "workspace_id": workspace_id,
    }
    if project_id:
        data["project_id"] = project_id
    if task_id:
        data["task_id"] = task_id
    if payload:
        data.update(payload)
    return data
