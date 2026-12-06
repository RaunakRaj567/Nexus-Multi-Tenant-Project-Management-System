from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import asc, case, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.projects import get_authorized_project
from app.core.exceptions import BadRequestException, ForbiddenException, NotFoundException
from app.core.redis_client import cache_client
from app.database.session import get_db
from app.models.comment import TaskAttachment, TaskComment
from app.models.task import Label, Task, TaskAssignee, TaskDependency, TaskLabel
from app.models.user import User
from app.models.workspace import WorkspaceMember
from app.permissions.policies import get_current_user, get_workspace_member, require_permission
from app.permissions.roles import PermissionCode, WorkspaceRole
from app.schemas.task import (
    LabelResponse,
    PaginatedTasksResponse,
    TaskAssigneeInfo,
    TaskAssignRequest,
    TaskCreate,
    TaskResponse,
    TaskStatusUpdate,
    TaskUpdate,
)
from app.services.notification_service import create_notification, record_activity
from app.websocket.events import EventType, build_event
from app.websocket.manager import ws_manager

router = APIRouter(tags=["Tasks"])

VALID_TRANSITIONS: dict[str, set[str]] = {
    "TODO": {"TODO", "IN_PROGRESS", "IN_REVIEW", "COMPLETED"},
    "IN_PROGRESS": {"TODO", "IN_PROGRESS", "IN_REVIEW", "COMPLETED"},
    "IN_REVIEW": {"TODO", "IN_PROGRESS", "IN_REVIEW", "COMPLETED"},
    "COMPLETED": {"TODO", "IN_PROGRESS", "IN_REVIEW", "COMPLETED"},
}


async def _hydrate_task(db: AsyncSession, task: Task) -> TaskResponse:
    assignee_rows = await db.execute(
        select(User.id, User.full_name, User.email)
        .join(TaskAssignee, TaskAssignee.user_id == User.id)
        .where(TaskAssignee.task_id == task.id)
    )
    assignees = [
        TaskAssigneeInfo(user_id=uid, full_name=name, email=email)
        for uid, name, email in assignee_rows.all()
    ]

    label_rows = await db.execute(
        select(Label)
        .join(TaskLabel, TaskLabel.label_id == Label.id)
        .where(TaskLabel.task_id == task.id)
    )
    labels = [LabelResponse.model_validate(lbl) for lbl in label_rows.scalars().all()]

    sub_count = int(
        (await db.execute(select(func.count(Task.id)).where(Task.parent_task_id == task.id))).scalar() or 0
    )
    cmt_count = int(
        (
            await db.execute(
                select(func.count(TaskComment.id)).where(
                    TaskComment.task_id == task.id, TaskComment.is_deleted == False  # noqa: E712
                )
            )
        ).scalar()
        or 0
    )
    att_count = int(
        (await db.execute(select(func.count(TaskAttachment.id)).where(TaskAttachment.task_id == task.id))).scalar()
        or 0
    )

    return TaskResponse(
        id=task.id,
        workspace_id=task.workspace_id,
        project_id=task.project_id,
        parent_task_id=task.parent_task_id,
        title=task.title,
        description=task.description,
        status=task.status,
        priority=task.priority,
        assignment_mode=task.assignment_mode,
        position=task.position,
        deadline=task.deadline,
        completed_at=task.completed_at,
        created_by_id=task.created_by_id,
        assignees=assignees,
        labels=labels,
        subtask_count=sub_count,
        comment_count=cmt_count,
        attachment_count=att_count,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


async def get_authorized_task(
    task_id: str,
    user: User,
    db: AsyncSession,
) -> tuple[Task, WorkspaceMember]:
    res = await db.execute(select(Task).where(Task.id == task_id))
    task = res.scalar_one_or_none()
    if not task:
        raise NotFoundException("Task not found")
    _, member = await get_workspace_member(task.workspace_id, user, db)
    return task, member


@router.post("/projects/{project_id}/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    project_id: str,
    payload: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project, member = await get_authorized_project(project_id, current_user, db)
    require_permission(member, PermissionCode.TASK_UPDATE)

    if payload.assignee_ids or payload.assignment_mode != "ASSIGNED":
        require_permission(member, PermissionCode.TASK_ASSIGN)

    assignee_ids = [] if payload.assignment_mode == "OPEN_TO_ALL" else list(set(payload.assignee_ids))

    task = Task(
        workspace_id=project.workspace_id,
        project_id=project.id,
        parent_task_id=payload.parent_task_id,
        title=payload.title.strip(),
        description=payload.description,
        status=payload.status,
        priority=payload.priority,
        assignment_mode=payload.assignment_mode,
        deadline=payload.deadline,
        created_by_id=current_user.id,
        completed_at=datetime.now(timezone.utc) if payload.status == "COMPLETED" else None,
    )
    db.add(task)
    await db.flush()

    if payload.assignment_mode == "OPEN_TO_ALL":
        ws_members = await db.execute(
            select(WorkspaceMember.user_id).where(
                WorkspaceMember.workspace_id == project.workspace_id,
                WorkspaceMember.role == WorkspaceRole.MEMBER.value,
            )
        )
        for (uid,) in ws_members.all():
            if uid != current_user.id:
                await create_notification(
                    db,
                    user_id=uid,
                    workspace_id=project.workspace_id,
                    event_type="TASK_OPEN",
                    title=f"Open task: {task.title}",
                    message=f"{current_user.full_name} posted an open task anyone can pick up: '{task.title}'.",
                    entity_type="TASK",
                    entity_id=task.id,
                )
    else:
        for uid in assignee_ids:
            ws_mem = (
                await db.execute(
                    select(WorkspaceMember).where(
                        WorkspaceMember.workspace_id == project.workspace_id,
                        WorkspaceMember.user_id == uid,
                    )
                )
            ).scalar_one_or_none()
            if not ws_mem:
                raise BadRequestException(f"User {uid} is not a member of this workspace")
            if ws_mem.role != WorkspaceRole.MEMBER.value:
                raise BadRequestException("Tasks can only be assigned to users with the MEMBER role")
            db.add(TaskAssignee(task_id=task.id, user_id=uid))
            if uid != current_user.id:
                notif_title = (
                    f"Collaboration: {task.title}"
                    if payload.assignment_mode == "COLLABORATION"
                    else f"Assigned: {task.title}"
                )
                await create_notification(
                    db,
                    user_id=uid,
                    workspace_id=project.workspace_id,
                    event_type="TASK_ASSIGNED",
                    title=notif_title,
                    message=f"{current_user.full_name} allocated you to '{task.title}'.",
                    entity_type="TASK",
                    entity_id=task.id,
                )

    await record_activity(
        db,
        workspace_id=project.workspace_id,
        actor_id=current_user.id,
        action="TASK_CREATED",
        entity_type="TASK",
        entity_id=task.id,
        new_values={"title": task.title, "status": task.status, "priority": task.priority},
    )
    await db.commit()
    await cache_client.invalidate_prefix(f"workspace:{project.workspace_id}:")
    await db.refresh(task)

    response = await _hydrate_task(db, task)
    await ws_manager.broadcast_to_project(
        project.id,
        build_event(
            EventType.TASK_CREATED,
            workspace_id=project.workspace_id,
            project_id=project.id,
            task_id=task.id,
            payload={"task": response.model_dump(mode="json")},
        ),
    )
    return response


@router.get("/projects/{project_id}/tasks", response_model=PaginatedTasksResponse)
async def list_tasks(
    project_id: str,
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    assignee_id: Optional[str] = Query(default=None),
    sort: str = Query(default="newest", pattern="^(newest|oldest|priority|deadline)$"),
    include_subtasks: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_authorized_project(project_id, current_user, db)

    filters = [Task.project_id == project_id]
    if not include_subtasks:
        filters.append(Task.parent_task_id.is_(None))
    if search:
        filters.append(Task.title.ilike(f"%{search}%"))
    if status_filter:
        filters.append(Task.status == status_filter)
    if priority:
        filters.append(Task.priority == priority)

    base_query = select(Task).where(*filters)
    if assignee_id:
        base_query = base_query.join(TaskAssignee, TaskAssignee.task_id == Task.id).where(
            TaskAssignee.user_id == assignee_id
        )

    count_query = select(func.count()).select_from(base_query.subquery())
    total = int((await db.execute(count_query)).scalar() or 0)

    if sort == "oldest":
        base_query = base_query.order_by(asc(Task.created_at))
    elif sort == "priority":
        priority_rank = case(
            (Task.priority == "URGENT", 1),
            (Task.priority == "HIGH", 2),
            (Task.priority == "MEDIUM", 3),
            else_=4,
        )
        base_query = base_query.order_by(asc(priority_rank), desc(Task.created_at))
    elif sort == "deadline":
        base_query = base_query.order_by(asc(Task.deadline.is_(None)), asc(Task.deadline))
    else:
        base_query = base_query.order_by(desc(Task.created_at))

    res = await db.execute(base_query.offset((page - 1) * page_size).limit(page_size))
    tasks = res.scalars().all()
    items = [await _hydrate_task(db, t) for t in tasks]
    return PaginatedTasksResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task, _ = await get_authorized_task(task_id, current_user, db)
    return await _hydrate_task(db, task)


@router.get("/tasks/{task_id}/subtasks", response_model=list[TaskResponse])
async def list_subtasks(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task, _ = await get_authorized_task(task_id, current_user, db)
    res = await db.execute(select(Task).where(Task.parent_task_id == task.id).order_by(asc(Task.created_at)))
    return [await _hydrate_task(db, t) for t in res.scalars().all()]


@router.patch("/tasks/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: str,
    payload: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task, member = await get_authorized_task(task_id, current_user, db)
    require_permission(member, PermissionCode.TASK_UPDATE)

    if member.role == WorkspaceRole.MEMBER.value and task.assignment_mode != "OPEN_TO_ALL":
        assigned = await db.execute(
            select(TaskAssignee).where(TaskAssignee.task_id == task.id, TaskAssignee.user_id == current_user.id)
        )
        if not assigned.scalar_one_or_none() and task.created_by_id != current_user.id:
            raise ForbiddenException("Members can only update tasks assigned to or created by them")

    old_vals = {"title": task.title, "priority": task.priority, "deadline": task.deadline}
    if payload.title is not None:
        task.title = payload.title.strip()
    if payload.description is not None:
        task.description = payload.description
    if payload.priority is not None:
        task.priority = payload.priority
    if payload.deadline is not None:
        task.deadline = payload.deadline

    await record_activity(
        db,
        workspace_id=task.workspace_id,
        actor_id=current_user.id,
        action="TASK_UPDATED",
        entity_type="TASK",
        entity_id=task.id,
        old_values=old_vals,
        new_values={"title": task.title, "priority": task.priority, "deadline": task.deadline},
    )
    await db.commit()
    await cache_client.invalidate_prefix(f"workspace:{task.workspace_id}:")
    await db.refresh(task)

    response = await _hydrate_task(db, task)
    await ws_manager.broadcast_to_project(
        task.project_id,
        build_event(
            EventType.TASK_UPDATED,
            workspace_id=task.workspace_id,
            project_id=task.project_id,
            task_id=task.id,
            payload={"task": response.model_dump(mode="json")},
        ),
    )
    return response


@router.patch("/tasks/{task_id}/status", response_model=TaskResponse)
async def update_task_status(
    task_id: str,
    payload: TaskStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task, member = await get_authorized_task(task_id, current_user, db)
    require_permission(member, PermissionCode.TASK_UPDATE)

    if payload.status not in VALID_TRANSITIONS.get(task.status, set()):
        raise BadRequestException(f"Invalid status transition from {task.status} to {payload.status}")

    old_status = task.status
    task.status = payload.status
    if payload.position is not None:
        task.position = payload.position
    task.completed_at = datetime.now(timezone.utc) if payload.status == "COMPLETED" else None

    await record_activity(
        db,
        workspace_id=task.workspace_id,
        actor_id=current_user.id,
        action="TASK_STATUS_CHANGED",
        entity_type="TASK",
        entity_id=task.id,
        old_values={"status": old_status},
        new_values={"status": payload.status},
    )
    await db.commit()
    await cache_client.invalidate_prefix(f"workspace:{task.workspace_id}:")
    await db.refresh(task)

    response = await _hydrate_task(db, task)
    await ws_manager.broadcast_to_project(
        task.project_id,
        build_event(
            EventType.TASK_STATUS_CHANGED,
            workspace_id=task.workspace_id,
            project_id=task.project_id,
            task_id=task.id,
            payload={"new_status": task.status, "task": response.model_dump(mode="json")},
        ),
    )
    return response


@router.post("/tasks/{task_id}/assign", response_model=TaskResponse)
async def assign_task(
    task_id: str,
    payload: TaskAssignRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task, member = await get_authorized_task(task_id, current_user, db)
    require_permission(member, PermissionCode.TASK_ASSIGN)

    existing_rows = await db.execute(select(TaskAssignee).where(TaskAssignee.task_id == task.id))
    for row in existing_rows.scalars().all():
        await db.delete(row)

    task.assignment_mode = payload.assignment_mode

    if payload.assignment_mode == "OPEN_TO_ALL":
        ws_members = await db.execute(
            select(WorkspaceMember.user_id).where(
                WorkspaceMember.workspace_id == task.workspace_id,
                WorkspaceMember.role == WorkspaceRole.MEMBER.value,
            )
        )
        for (uid,) in ws_members.all():
            if uid != current_user.id:
                await create_notification(
                    db,
                    user_id=uid,
                    workspace_id=task.workspace_id,
                    event_type="TASK_OPEN",
                    title=f"Open task: {task.title}",
                    message=f"{current_user.full_name} opened '{task.title}' to all members.",
                    entity_type="TASK",
                    entity_id=task.id,
                )
    else:
        for uid in set(payload.user_ids):
            # Verify user belongs to workspace and has MEMBER role
            ws_mem_res = await db.execute(
                select(WorkspaceMember).where(
                    WorkspaceMember.workspace_id == task.workspace_id,
                    WorkspaceMember.user_id == uid,
                )
            )
            ws_mem = ws_mem_res.scalar_one_or_none()
            if not ws_mem:
                raise BadRequestException(f"User {uid} is not a member of this workspace")
            if ws_mem.role != WorkspaceRole.MEMBER.value:
                raise BadRequestException("Tasks can only be assigned to users with the MEMBER role")
            db.add(TaskAssignee(task_id=task.id, user_id=uid))
            if uid != current_user.id:
                notif_title = (
                    f"Collaboration: {task.title}"
                    if payload.assignment_mode == "COLLABORATION"
                    else f"Assigned: {task.title}"
                )
                await create_notification(
                    db,
                    user_id=uid,
                    workspace_id=task.workspace_id,
                    event_type="TASK_ASSIGNED",
                    title=notif_title,
                    message=f"{current_user.full_name} allocated you to '{task.title}'.",
                    entity_type="TASK",
                    entity_id=task.id,
                )

    await record_activity(
        db,
        workspace_id=task.workspace_id,
        actor_id=current_user.id,
        action="TASK_ASSIGNED",
        entity_type="TASK",
        entity_id=task.id,
        new_values={"assignee_ids": payload.user_ids},
    )
    await db.commit()
    await cache_client.invalidate_prefix(f"workspace:{task.workspace_id}:")

    response = await _hydrate_task(db, task)
    await ws_manager.broadcast_to_project(
        task.project_id,
        build_event(
            EventType.TASK_ASSIGNED,
            workspace_id=task.workspace_id,
            project_id=task.project_id,
            task_id=task.id,
            payload={"task": response.model_dump(mode="json")},
        ),
    )
    return response


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task, member = await get_authorized_task(task_id, current_user, db)
    require_permission(member, PermissionCode.TASK_DELETE)

    project_id = task.project_id
    workspace_id = task.workspace_id
    old_vals = {"title": task.title, "status": task.status, "project_id": project_id}

    await db.delete(task)
    await record_activity(
        db,
        workspace_id=workspace_id,
        actor_id=current_user.id,
        action="TASK_DELETED",
        entity_type="TASK",
        entity_id=task_id,
        old_values=old_vals,
    )
    await db.commit()
    await cache_client.invalidate_prefix(f"workspace:{workspace_id}:")

    await ws_manager.broadcast_to_project(
        project_id,
        build_event(EventType.TASK_DELETED, workspace_id=workspace_id, project_id=project_id, task_id=task_id),
    )


@router.post("/tasks/{task_id}/labels/{label_id}", status_code=status.HTTP_204_NO_CONTENT)
async def add_label_to_task(
    task_id: str,
    label_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task, member = await get_authorized_task(task_id, current_user, db)
    require_permission(member, PermissionCode.TASK_UPDATE)

    existing = await db.execute(
        select(TaskLabel).where(TaskLabel.task_id == task.id, TaskLabel.label_id == label_id)
    )
    if not existing.scalar_one_or_none():
        db.add(TaskLabel(task_id=task.id, label_id=label_id))
        await db.commit()


@router.post("/tasks/{task_id}/dependencies/{depends_on_task_id}", status_code=status.HTTP_201_CREATED)
async def add_task_dependency(
    task_id: str,
    depends_on_task_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if task_id == depends_on_task_id:
        raise BadRequestException("A task cannot depend on itself")
    task, member = await get_authorized_task(task_id, current_user, db)
    require_permission(member, PermissionCode.TASK_UPDATE)
    dep_task, _ = await get_authorized_task(depends_on_task_id, current_user, db)
    if dep_task.workspace_id != task.workspace_id:
        raise BadRequestException("Cross-workspace dependencies are not allowed")

    existing = await db.execute(
        select(TaskDependency).where(
            TaskDependency.task_id == task_id,
            TaskDependency.depends_on_task_id == depends_on_task_id,
        )
    )
    if not existing.scalar_one_or_none():
        db.add(TaskDependency(task_id=task_id, depends_on_task_id=depends_on_task_id))
        await db.commit()
    return {"message": "Dependency added"}
