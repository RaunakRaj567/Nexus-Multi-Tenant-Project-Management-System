import json
import re
import secrets

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    ForbiddenException,
    NotFoundException,
)
from app.core.redis_client import cache_client
from app.core.security import hash_password
from app.database.session import get_db
from app.models.notification import ActivityLog
from app.models.task import Label
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember
from app.permissions.policies import get_current_user, get_workspace_member, require_permission
from app.permissions.roles import PermissionCode, WorkspaceRole
from app.schemas.task import LabelCreate, LabelResponse
from app.schemas.workspace import (
    MemberRoleUpdate,
    WorkspaceCreate,
    WorkspaceMemberResponse,
    WorkspaceResponse,
    WorkspaceUpdate,
)
from app.services.notification_service import record_activity

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "workspace"
    return f"{base}-{secrets.token_hex(3)}"


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    payload: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # If the user already belongs to workspaces, only ADMIN / OWNER may create new workspaces
    mem_res = await db.execute(
        select(WorkspaceMember.role).where(WorkspaceMember.user_id == current_user.id)
    )
    existing_roles = [r for (r,) in mem_res.all()]
    if existing_roles and not any(
        r in (WorkspaceRole.OWNER.value, WorkspaceRole.ADMIN.value) for r in existing_roles
    ):
        raise ForbiddenException("Only Admins can create a new workspace")

    workspace = Workspace(
        name=payload.name.strip(),
        slug=_slugify(payload.name),
        description=payload.description,
        logo_url=payload.logo_url,
        owner_id=current_user.id,
    )
    db.add(workspace)
    await db.flush()

    membership = WorkspaceMember(
        workspace_id=workspace.id,
        user_id=current_user.id,
        role=WorkspaceRole.OWNER.value,
    )
    db.add(membership)
    await record_activity(
        db,
        workspace_id=workspace.id,
        actor_id=current_user.id,
        action="WORKSPACE_CREATED",
        entity_type="WORKSPACE",
        entity_id=workspace.id,
        new_values={"name": workspace.name},
    )
    await db.commit()
    await db.refresh(workspace)
    return WorkspaceResponse(**workspace.__dict__, role=WorkspaceRole.OWNER.value)


@router.get("", response_model=list[WorkspaceResponse])
async def list_my_workspaces(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(
            WorkspaceMember.user_id == current_user.id,
            Workspace.is_archived == False,  # noqa: E712
        )
        .order_by(Workspace.created_at.desc())
    )
    rows = res.all()
    return [WorkspaceResponse(**ws.__dict__, role=role) for ws, role in rows]


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
async def get_workspace(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    workspace, member = await get_workspace_member(workspace_id, current_user, db)
    return WorkspaceResponse(**workspace.__dict__, role=member.role)


@router.patch("/{workspace_id}", response_model=WorkspaceResponse)
async def update_workspace(
    workspace_id: str,
    payload: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    workspace, member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(member, PermissionCode.WORKSPACE_MANAGE)

    old_vals = {"name": workspace.name, "description": workspace.description}
    if payload.name is not None:
        workspace.name = payload.name.strip()
    if payload.description is not None:
        workspace.description = payload.description
    if payload.logo_url is not None:
        workspace.logo_url = payload.logo_url
    if payload.default_task_statuses is not None:
        workspace.default_task_statuses = json.dumps(payload.default_task_statuses)

    await record_activity(
        db,
        workspace_id=workspace.id,
        actor_id=current_user.id,
        action="WORKSPACE_UPDATED",
        entity_type="WORKSPACE",
        entity_id=workspace.id,
        old_values=old_vals,
        new_values={"name": workspace.name, "description": workspace.description},
    )
    await db.commit()
    await cache_client.invalidate_prefix(f"workspace:{workspace.id}:")
    await db.refresh(workspace)
    return WorkspaceResponse(**workspace.__dict__, role=member.role)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_workspace(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    workspace, member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(member, PermissionCode.WORKSPACE_ARCHIVE)

    workspace.is_archived = True
    await record_activity(
        db,
        workspace_id=workspace.id,
        actor_id=current_user.id,
        action="WORKSPACE_ARCHIVED",
        entity_type="WORKSPACE",
        entity_id=workspace.id,
    )
    await db.commit()
    await cache_client.invalidate_prefix(f"workspace:{workspace.id}:")


@router.get("/{workspace_id}/members", response_model=list[WorkspaceMemberResponse])
async def list_workspace_members(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_workspace_member(workspace_id, current_user, db)
    res = await db.execute(
        select(WorkspaceMember, User)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.created_at.asc())
    )
    return [
        WorkspaceMemberResponse(
            id=m.id,
            user_id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=m.role,
            created_at=m.created_at,
        )
        for m, u in res.all()
    ]


@router.patch("/{workspace_id}/members/{user_id}", response_model=WorkspaceMemberResponse)
async def update_member_role(
    workspace_id: str,
    user_id: str,
    payload: MemberRoleUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    workspace, actor_member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(actor_member, PermissionCode.MEMBER_ROLE_UPDATE)

    res = await db.execute(
        select(WorkspaceMember, User)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user_id)
    )
    row = res.first()
    if not row:
        raise NotFoundException("Member not found")
    target_member, target_user = row

    if target_member.role == WorkspaceRole.OWNER.value and actor_member.role != WorkspaceRole.OWNER.value:
        raise ForbiddenException("Only an Owner can modify another Owner's role")
    if payload.role == WorkspaceRole.OWNER.value and actor_member.role != WorkspaceRole.OWNER.value:
        raise ForbiddenException("Only an Owner can assign the Owner role")

    old_role = target_member.role
    target_member.role = payload.role
    await record_activity(
        db,
        workspace_id=workspace.id,
        actor_id=current_user.id,
        action="MEMBER_ROLE_UPDATED",
        entity_type="WORKSPACE_MEMBER",
        entity_id=target_member.id,
        old_values={"role": old_role},
        new_values={"role": payload.role},
    )
    await db.commit()
    return WorkspaceMemberResponse(
        id=target_member.id,
        user_id=target_user.id,
        email=target_user.email,
        full_name=target_user.full_name,
        role=target_member.role,
        created_at=target_member.created_at,
    )


@router.delete("/{workspace_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    workspace_id: str,
    user_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    workspace, actor_member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(actor_member, PermissionCode.MEMBER_REMOVE)

    res = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )
    target = res.scalar_one_or_none()
    if not target:
        raise NotFoundException("Member not found")
    if target.user_id == workspace.owner_id:
        raise BadRequestException("Cannot remove the workspace owner")

    await db.delete(target)
    await record_activity(
        db,
        workspace_id=workspace.id,
        actor_id=current_user.id,
        action="MEMBER_REMOVED",
        entity_type="WORKSPACE_MEMBER",
        entity_id=target.id,
        old_values={"user_id": user_id},
    )
    await db.commit()


class DemoAddMemberRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    role: str = Field(default="MEMBER", pattern="^(OWNER|ADMIN|MANAGER|MEMBER)$")


@router.post(
    "/{workspace_id}/members/demo-add",
    response_model=WorkspaceMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
async def demo_add_member(
    workspace_id: str,
    payload: DemoAddMemberRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Directly provision or attach a user to a workspace in development/demo mode."""
    if settings.ENVIRONMENT == "production":
        raise ForbiddenException("Demo member provisioning is disabled in production")

    workspace, actor_member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(actor_member, PermissionCode.MEMBER_INVITE)

    if actor_member.role == WorkspaceRole.MANAGER.value and payload.role != WorkspaceRole.MEMBER.value:
        raise ForbiddenException("Managers can only add users with the MEMBER role")

    email = payload.email.lower()
    user_res = await db.execute(select(User).where(User.email == email))
    target_user = user_res.scalar_one_or_none()
    if not target_user:
        target_user = User(
            email=email,
            full_name=payload.full_name.strip(),
            hashed_password=hash_password(secrets.token_urlsafe(24)),
            is_verified=True,
            is_active=True,
        )
        db.add(target_user)
        await db.flush()

    existing_mem = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace.id,
            WorkspaceMember.user_id == target_user.id,
        )
    )
    if existing_mem.scalar_one_or_none():
        raise ConflictException("User is already a member of this workspace")

    member = WorkspaceMember(
        workspace_id=workspace.id,
        user_id=target_user.id,
        role=payload.role,
    )
    db.add(member)
    await record_activity(
        db,
        workspace_id=workspace.id,
        actor_id=current_user.id,
        action="DEMO_MEMBER_ADDED",
        entity_type="WORKSPACE_MEMBER",
        entity_id=target_user.id,
        new_values={"email": email, "role": payload.role},
    )
    await db.commit()
    await db.refresh(member)
    return WorkspaceMemberResponse(
        id=member.id,
        user_id=target_user.id,
        email=target_user.email,
        full_name=target_user.full_name,
        role=member.role,
        created_at=member.created_at,
    )


@router.get("/{workspace_id}/labels", response_model=list[LabelResponse])
async def list_labels(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_workspace_member(workspace_id, current_user, db)
    res = await db.execute(select(Label).where(Label.workspace_id == workspace_id))
    return res.scalars().all()


@router.post("/{workspace_id}/labels", response_model=LabelResponse, status_code=status.HTTP_201_CREATED)
async def create_label(
    workspace_id: str,
    payload: LabelCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _, member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(member, PermissionCode.PROJECT_UPDATE)
    label = Label(workspace_id=workspace_id, name=payload.name.strip(), color=payload.color)
    db.add(label)
    await db.commit()
    await db.refresh(label)
    return label


@router.get("/{workspace_id}/audit-logs")
async def list_audit_logs(
    workspace_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _, member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(member, PermissionCode.AUDIT_VIEW)

    res = await db.execute(
        select(ActivityLog, User.full_name, User.email)
        .outerjoin(User, User.id == ActivityLog.actor_id)
        .where(ActivityLog.workspace_id == workspace_id)
        .order_by(ActivityLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = []
    for log, actor_name, actor_email in res.all():
        items.append(
            {
                "id": log.id,
                "workspace_id": log.workspace_id,
                "actor_id": log.actor_id,
                "actor_name": actor_name or "System",
                "actor_email": actor_email,
                "action": log.action,
                "entity_type": log.entity_type,
                "entity_id": log.entity_id,
                "old_values": log.old_values,
                "new_values": log.new_values,
                "created_at": log.created_at,
            }
        )
    return {"items": items, "page": page, "page_size": page_size}
