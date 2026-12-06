from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictException, NotFoundException
from app.core.redis_client import cache_client
from app.database.session import get_db
from app.models.project import Project, ProjectMember
from app.models.task import Task
from app.models.user import User
from app.models.workspace import WorkspaceMember
from app.permissions.policies import get_current_user, get_workspace_member, require_permission
from app.permissions.roles import PermissionCode
from app.schemas.project import (
    ProjectCreate,
    ProjectMemberAdd,
    ProjectMemberResponse,
    ProjectResponse,
    ProjectUpdate,
)
from app.services.notification_service import create_notification, record_activity

router = APIRouter(tags=["Projects"])


async def _build_project_response(db: AsyncSession, project: Project) -> ProjectResponse:
    total_res = await db.execute(
        select(func.count(Task.id)).where(Task.project_id == project.id, Task.parent_task_id.is_(None))
    )
    total = int(total_res.scalar() or 0)
    done_res = await db.execute(
        select(func.count(Task.id)).where(
            Task.project_id == project.id,
            Task.parent_task_id.is_(None),
            Task.status == "COMPLETED",
        )
    )
    completed = int(done_res.scalar() or 0)
    progress = round((completed / total) * 100, 1) if total > 0 else 0.0
    return ProjectResponse(
        id=project.id,
        workspace_id=project.workspace_id,
        name=project.name,
        description=project.description,
        status=project.status,
        priority=project.priority,
        deadline=project.deadline,
        manager_id=project.manager_id,
        created_by_id=project.created_by_id,
        is_archived=project.is_archived,
        task_count=total,
        completed_task_count=completed,
        progress_percent=progress,
        created_at=project.created_at,
    )


async def get_authorized_project(
    project_id: str,
    user: User,
    db: AsyncSession,
) -> tuple[Project, WorkspaceMember]:
    res = await db.execute(select(Project).where(Project.id == project_id, Project.is_archived == False))  # noqa: E712
    project = res.scalar_one_or_none()
    if not project:
        raise NotFoundException("Project not found")
    _, member = await get_workspace_member(project.workspace_id, user, db)
    return project, member


@router.post("/workspaces/{workspace_id}/projects", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    workspace_id: str,
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _, member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(member, PermissionCode.PROJECT_CREATE)

    project = Project(
        workspace_id=workspace_id,
        name=payload.name.strip(),
        description=payload.description,
        priority=payload.priority,
        deadline=payload.deadline,
        manager_id=payload.manager_id or current_user.id,
        created_by_id=current_user.id,
    )
    db.add(project)
    await db.flush()

    db.add(ProjectMember(project_id=project.id, user_id=current_user.id, role="MANAGER"))
    if payload.manager_id and payload.manager_id != current_user.id:
        db.add(ProjectMember(project_id=project.id, user_id=payload.manager_id, role="MANAGER"))
        await create_notification(
            db,
            user_id=payload.manager_id,
            workspace_id=workspace_id,
            event_type="PROJECT_CREATED",
            title=f"Assigned as manager on {project.name}",
            message=f"{current_user.full_name} created project '{project.name}'.",
            entity_type="PROJECT",
            entity_id=project.id,
        )

    await record_activity(
        db,
        workspace_id=workspace_id,
        actor_id=current_user.id,
        action="PROJECT_CREATED",
        entity_type="PROJECT",
        entity_id=project.id,
        new_values={"name": project.name, "priority": project.priority},
    )
    await db.commit()
    await cache_client.invalidate_prefix(f"workspace:{workspace_id}:")
    await db.refresh(project)
    return await _build_project_response(db, project)


@router.get("/workspaces/{workspace_id}/projects", response_model=list[ProjectResponse])
async def list_projects(
    workspace_id: str,
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_workspace_member(workspace_id, current_user, db)
    query = select(Project).where(Project.workspace_id == workspace_id, Project.is_archived == False)  # noqa: E712
    if search:
        query = query.where(Project.name.ilike(f"%{search}%"))
    if status_filter:
        query = query.where(Project.status == status_filter)
    if priority:
        query = query.where(Project.priority == priority)
    query = query.order_by(Project.created_at.desc())

    res = await db.execute(query)
    projects = res.scalars().all()
    return [await _build_project_response(db, p) for p in projects]


@router.get("/projects/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project, _ = await get_authorized_project(project_id, current_user, db)
    return await _build_project_response(db, project)


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: str,
    payload: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project, member = await get_authorized_project(project_id, current_user, db)
    require_permission(member, PermissionCode.PROJECT_UPDATE)

    old_vals = {"name": project.name, "status": project.status, "priority": project.priority}
    if payload.name is not None:
        project.name = payload.name.strip()
    if payload.description is not None:
        project.description = payload.description
    if payload.status is not None:
        project.status = payload.status
        if payload.status == "ARCHIVED":
            project.is_archived = True
    if payload.priority is not None:
        project.priority = payload.priority
    if payload.deadline is not None:
        project.deadline = payload.deadline
    if payload.manager_id is not None:
        project.manager_id = payload.manager_id

    await record_activity(
        db,
        workspace_id=project.workspace_id,
        actor_id=current_user.id,
        action="PROJECT_UPDATED",
        entity_type="PROJECT",
        entity_id=project.id,
        old_values=old_vals,
        new_values={"name": project.name, "status": project.status, "priority": project.priority},
    )
    await db.commit()
    await cache_client.invalidate_prefix(f"workspace:{project.workspace_id}:")
    await db.refresh(project)
    return await _build_project_response(db, project)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project, member = await get_authorized_project(project_id, current_user, db)
    require_permission(member, PermissionCode.PROJECT_DELETE)

    project.is_archived = True
    project.status = "ARCHIVED"
    await record_activity(
        db,
        workspace_id=project.workspace_id,
        actor_id=current_user.id,
        action="PROJECT_ARCHIVED",
        entity_type="PROJECT",
        entity_id=project.id,
    )
    await db.commit()
    await cache_client.invalidate_prefix(f"workspace:{project.workspace_id}:")


@router.get("/projects/{project_id}/members", response_model=list[ProjectMemberResponse])
async def list_project_members(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_authorized_project(project_id, current_user, db)
    res = await db.execute(
        select(ProjectMember, User)
        .join(User, User.id == ProjectMember.user_id)
        .where(ProjectMember.project_id == project_id)
    )
    return [
        ProjectMemberResponse(
            id=pm.id,
            project_id=pm.project_id,
            user_id=u.id,
            full_name=u.full_name,
            email=u.email,
            role=pm.role,
        )
        for pm, u in res.all()
    ]


@router.post("/projects/{project_id}/members", response_model=ProjectMemberResponse, status_code=status.HTTP_201_CREATED)
async def add_project_member(
    project_id: str,
    payload: ProjectMemberAdd,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project, member = await get_authorized_project(project_id, current_user, db)
    require_permission(member, PermissionCode.PROJECT_UPDATE)

    # Ensure target user is a member of the workspace
    ws_mem = await db.execute(
        select(WorkspaceMember, User)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(WorkspaceMember.workspace_id == project.workspace_id, WorkspaceMember.user_id == payload.user_id)
    )
    row = ws_mem.first()
    if not row:
        raise NotFoundException("User is not a member of this workspace")
    _, target_user = row

    existing = await db.execute(
        select(ProjectMember).where(ProjectMember.project_id == project_id, ProjectMember.user_id == payload.user_id)
    )
    if existing.scalar_one_or_none():
        raise ConflictException("User is already a project member")

    pm = ProjectMember(project_id=project_id, user_id=payload.user_id, role=payload.role)
    db.add(pm)
    await create_notification(
        db,
        user_id=payload.user_id,
        workspace_id=project.workspace_id,
        event_type="PROJECT_MEMBER_ADDED",
        title=f"Added to project {project.name}",
        message=f"You were added to project '{project.name}'.",
        entity_type="PROJECT",
        entity_id=project.id,
    )
    await db.commit()
    await db.refresh(pm)
    return ProjectMemberResponse(
        id=pm.id,
        project_id=pm.project_id,
        user_id=target_user.id,
        full_name=target_user.full_name,
        email=target_user.email,
        role=pm.role,
    )
