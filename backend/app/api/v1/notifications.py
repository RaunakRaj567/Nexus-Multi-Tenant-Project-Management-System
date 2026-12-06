from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.core.redis_client import cache_client
from app.database.session import get_db
from app.models.notification import Notification
from app.models.project import Project
from app.models.task import Task, TaskAssignee
from app.models.user import User
from app.models.workspace import WorkspaceMember
from app.permissions.policies import get_current_user, get_workspace_member, require_permission
from app.permissions.roles import PermissionCode

router = APIRouter(tags=["Notifications & Analytics"])


# --- Notifications ---

@router.get("/notifications")
async def list_notifications(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
    )
    items = res.scalars().all()
    return [
        {
            "id": n.id,
            "workspace_id": n.workspace_id,
            "event_type": n.event_type,
            "title": n.title,
            "message": n.message,
            "entity_type": n.entity_type,
            "entity_id": n.entity_id,
            "is_read": n.is_read,
            "created_at": n.created_at,
        }
        for n in items
    ]


@router.get("/notifications/unread-count")
async def unread_count(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cnt = (
        await db.execute(
            select(func.count(Notification.id)).where(
                Notification.user_id == current_user.id,
                Notification.is_read == False,  # noqa: E712
            )
        )
    ).scalar() or 0
    return {"unread_count": int(cnt)}


@router.patch("/notifications/{notification_id}/read")
async def mark_read(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
        )
    )
    notif = res.scalar_one_or_none()
    if not notif:
        raise NotFoundException("Notification not found")
    notif.is_read = True
    await db.commit()
    return {"id": notif.id, "is_read": True}


@router.post("/notifications/read-all", status_code=status.HTTP_200_OK)
async def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        update(Notification)
        .where(Notification.user_id == current_user.id, Notification.is_read == False)  # noqa: E712
        .values(is_read=True)
    )
    await db.commit()
    return {"message": "All notifications marked as read"}


# --- Analytics (with Redis caching) ---

@router.get("/workspaces/{workspace_id}/analytics/overview")
async def analytics_overview(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _, member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(member, PermissionCode.ANALYTICS_VIEW_LIMITED)

    cache_key = f"workspace:{workspace_id}:analytics:overview:{current_user.id}:{member.role}"
    cached = await cache_client.get_json(cache_key)
    if cached is not None:
        return cached

    now = datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)

    total_projects = int(
        (
            await db.execute(
                select(func.count(Project.id)).where(
                    Project.workspace_id == workspace_id, Project.is_archived == False  # noqa: E712
                )
            )
        ).scalar()
        or 0
    )
    active_projects = int(
        (
            await db.execute(
                select(func.count(Project.id)).where(
                    Project.workspace_id == workspace_id,
                    Project.is_archived == False,  # noqa: E712
                    Project.status == "ACTIVE",
                )
            )
        ).scalar()
        or 0
    )
    completed_projects = int(
        (
            await db.execute(
                select(func.count(Project.id)).where(
                    Project.workspace_id == workspace_id,
                    Project.is_archived == False,  # noqa: E712
                    Project.status == "COMPLETED",
                )
            )
        ).scalar()
        or 0
    )

    total_tasks = int(
        (await db.execute(select(func.count(Task.id)).where(Task.workspace_id == workspace_id))).scalar() or 0
    )
    completed_tasks = int(
        (
            await db.execute(
                select(func.count(Task.id)).where(Task.workspace_id == workspace_id, Task.status == "COMPLETED")
            )
        ).scalar()
        or 0
    )
    pending_tasks = total_tasks - completed_tasks
    overdue_tasks = int(
        (
            await db.execute(
                select(func.count(Task.id)).where(
                    Task.workspace_id == workspace_id,
                    Task.status != "COMPLETED",
                    Task.deadline.is_not(None),
                    Task.deadline < now,
                )
            )
        ).scalar()
        or 0
    )
    completed_this_week = int(
        (
            await db.execute(
                select(func.count(Task.id)).where(
                    Task.workspace_id == workspace_id,
                    Task.status == "COMPLETED",
                    Task.completed_at.is_not(None),
                    Task.completed_at >= week_ago,
                )
            )
        ).scalar()
        or 0
    )
    assigned_to_me = int(
        (
            await db.execute(
                select(func.count(Task.id))
                .join(TaskAssignee, TaskAssignee.task_id == Task.id)
                .where(Task.workspace_id == workspace_id, TaskAssignee.user_id == current_user.id)
            )
        ).scalar()
        or 0
    )

    data = {
        "total_projects": total_projects,
        "active_projects": active_projects,
        "completed_projects": completed_projects,
        "total_tasks": total_tasks,
        "pending_tasks": pending_tasks,
        "completed_tasks": completed_tasks,
        "overdue_tasks": overdue_tasks,
        "overdue_percentage": round((overdue_tasks / total_tasks) * 100, 1) if total_tasks else 0.0,
        "completed_this_week": completed_this_week,
        "assigned_to_me": assigned_to_me,
    }
    await cache_client.set_json(cache_key, data, ttl_seconds=30)
    return data


@router.get("/workspaces/{workspace_id}/analytics/tasks")
async def analytics_tasks(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _, member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(member, PermissionCode.ANALYTICS_VIEW_LIMITED)

    status_rows = await db.execute(
        select(Task.status, func.count(Task.id))
        .where(Task.workspace_id == workspace_id)
        .group_by(Task.status)
    )
    priority_rows = await db.execute(
        select(Task.priority, func.count(Task.id))
        .where(Task.workspace_id == workspace_id)
        .group_by(Task.priority)
    )
    return {
        "by_status": [{"status": s, "count": int(c)} for s, c in status_rows.all()],
        "by_priority": [{"priority": p, "count": int(c)} for p, c in priority_rows.all()],
    }


@router.get("/workspaces/{workspace_id}/analytics/projects")
async def analytics_projects(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _, member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(member, PermissionCode.ANALYTICS_VIEW_LIMITED)

    res = await db.execute(
        select(Project).where(Project.workspace_id == workspace_id, Project.is_archived == False)  # noqa: E712
    )
    projects = res.scalars().all()
    summary = []
    for p in projects:
        total = int((await db.execute(select(func.count(Task.id)).where(Task.project_id == p.id))).scalar() or 0)
        done = int(
            (
                await db.execute(
                    select(func.count(Task.id)).where(Task.project_id == p.id, Task.status == "COMPLETED")
                )
            ).scalar()
            or 0
        )
        summary.append(
            {
                "project_id": p.id,
                "name": p.name,
                "status": p.status,
                "total_tasks": total,
                "completed_tasks": done,
                "completion_rate": round((done / total) * 100, 1) if total else 0.0,
            }
        )
    return {"projects": summary}


@router.get("/workspaces/{workspace_id}/analytics/members")
async def analytics_members(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _, member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(member, PermissionCode.ANALYTICS_VIEW_FULL)

    res = await db.execute(
        select(User.id, User.full_name, WorkspaceMember.role, func.count(TaskAssignee.id))
        .join(WorkspaceMember, WorkspaceMember.user_id == User.id)
        .outerjoin(TaskAssignee, TaskAssignee.user_id == User.id)
        .outerjoin(Task, (Task.id == TaskAssignee.task_id) & (Task.workspace_id == workspace_id))
        .where(WorkspaceMember.workspace_id == workspace_id)
        .group_by(User.id, User.full_name, WorkspaceMember.role)
    )
    return {
        "members": [
            {"user_id": uid, "full_name": name, "role": role, "assigned_tasks": int(cnt)}
            for uid, name, role, cnt in res.all()
        ]
    }
