from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    NotFoundException,
    RateLimitException,
)
from app.core.redis_client import cache_client
from app.core.security import generate_secure_token, hash_token
from app.database.session import get_db
from app.models.membership import Invitation
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember
from app.permissions.policies import get_current_user, get_workspace_member, require_permission
from app.permissions.roles import PermissionCode, WorkspaceRole
from app.schemas.workspace import (
    InvitationCreate,
    InvitationInspectResponse,
    InvitationResponse,
    WorkspaceMemberResponse,
)
from app.services.notification_service import create_notification, record_activity
from app.workers.tasks import enqueue_email

router = APIRouter(tags=["Invitations"])


@router.post(
    "/workspaces/{workspace_id}/invitations",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_invitation(
    workspace_id: str,
    payload: InvitationCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    client_ip = request.client.host if request.client else "unknown"
    if not await cache_client.check_rate_limit(f"rl:invite:{client_ip}", 30, 60):
        raise RateLimitException()

    workspace, member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(member, PermissionCode.MEMBER_INVITE)

    if member.role == WorkspaceRole.MANAGER.value and payload.role != WorkspaceRole.MEMBER.value:
        raise BadRequestException("Managers can only invite users with the MEMBER role")

    email = payload.email.lower()
    # Prevent inviting an existing workspace member
    existing_user = await db.execute(select(User).where(User.email == email))
    target_user = existing_user.scalar_one_or_none()
    if target_user:
        existing_mem = await db.execute(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == target_user.id,
            )
        )
        if existing_mem.scalar_one_or_none():
            raise ConflictException("User is already a member of this workspace")

    # Duplicate pending invitation prevention
    existing_inv = await db.execute(
        select(Invitation).where(
            Invitation.workspace_id == workspace_id,
            Invitation.email == email,
            Invitation.status == "PENDING",
        )
    )
    if existing_inv.scalar_one_or_none():
        raise ConflictException("A pending invitation already exists for this email")

    raw_token = generate_secure_token()
    invitation = Invitation(
        workspace_id=workspace_id,
        email=email,
        role=payload.role,
        token_hash=hash_token(raw_token),
        invited_by_id=current_user.id,
        status="PENDING",
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add(invitation)
    await db.flush()

    await record_activity(
        db,
        workspace_id=workspace_id,
        actor_id=current_user.id,
        action="INVITATION_CREATED",
        entity_type="INVITATION",
        entity_id=invitation.id,
        new_values={"email": email, "role": payload.role},
    )
    if target_user:
        await create_notification(
            db,
            user_id=target_user.id,
            workspace_id=workspace_id,
            event_type="WORKSPACE_INVITATION",
            title=f"Invitation to {workspace.name}",
            message=f"{current_user.full_name} invited you to join {workspace.name} as {payload.role}.",
            entity_type="INVITATION",
            entity_id=invitation.id,
        )
    await db.commit()
    await db.refresh(invitation)

    enqueue_email(
        email,
        f"You're invited to {workspace.name} on Nexus",
        f"Accept your invitation using token: {raw_token}",
    )

    return InvitationResponse(
        id=invitation.id,
        workspace_id=invitation.workspace_id,
        email=invitation.email,
        role=invitation.role,
        status=invitation.status,
        expires_at=invitation.expires_at,
        created_at=invitation.created_at,
        raw_token=raw_token,
    )


@router.get("/workspaces/{workspace_id}/invitations", response_model=list[InvitationResponse])
async def list_invitations(
    workspace_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _, member = await get_workspace_member(workspace_id, current_user, db)
    require_permission(member, PermissionCode.MEMBER_INVITE)
    res = await db.execute(
        select(Invitation)
        .where(Invitation.workspace_id == workspace_id)
        .order_by(Invitation.created_at.desc())
    )
    return res.scalars().all()


@router.get("/invitations/{token}", response_model=InvitationInspectResponse)
async def inspect_invitation(token: str, request: Request, db: AsyncSession = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    if not await cache_client.check_rate_limit(f"rl:inspect_inv:{client_ip}", 30, 60):
        raise RateLimitException()

    digest = hash_token(token)
    res = await db.execute(
        select(Invitation, Workspace.name)
        .join(Workspace, Workspace.id == Invitation.workspace_id)
        .where(Invitation.token_hash == digest)
    )
    row = res.first()
    if not row:
        raise NotFoundException("Invitation not found")
    inv, ws_name = row
    return InvitationInspectResponse(
        id=inv.id,
        workspace_id=inv.workspace_id,
        workspace_name=ws_name,
        email=inv.email,
        role=inv.role,
        status=inv.status,
        expires_at=inv.expires_at,
    )


@router.post("/invitations/{token}/accept", response_model=WorkspaceMemberResponse)
async def accept_invitation(
    token: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    digest = hash_token(token)
    res = await db.execute(select(Invitation).where(Invitation.token_hash == digest))
    inv = res.scalar_one_or_none()
    if not inv:
        raise NotFoundException("Invitation not found")
    if inv.status != "PENDING":
        raise BadRequestException(f"Invitation is already {inv.status.lower()}")

    exp = inv.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        inv.status = "EXPIRED"
        await db.commit()
        raise BadRequestException("Invitation has expired")

    if inv.email.lower() != current_user.email.lower():
        raise BadRequestException("This invitation was issued for a different email address")

    existing = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == inv.workspace_id,
            WorkspaceMember.user_id == current_user.id,
        )
    )
    if existing.scalar_one_or_none():
        raise ConflictException("You are already a member of this workspace")

    member = WorkspaceMember(
        workspace_id=inv.workspace_id,
        user_id=current_user.id,
        role=inv.role,
    )
    db.add(member)
    inv.status = "ACCEPTED"
    inv.accepted_at = datetime.now(timezone.utc)

    await record_activity(
        db,
        workspace_id=inv.workspace_id,
        actor_id=current_user.id,
        action="INVITATION_ACCEPTED",
        entity_type="WORKSPACE_MEMBER",
        entity_id=current_user.id,
        new_values={"role": inv.role},
    )
    await db.commit()
    await db.refresh(member)

    return WorkspaceMemberResponse(
        id=member.id,
        user_id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=member.role,
        created_at=member.created_at,
    )


@router.post("/invitations/{invitation_id}/revoke")
async def revoke_invitation(
    invitation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Invitation).where(Invitation.id == invitation_id))
    inv = res.scalar_one_or_none()
    if not inv:
        raise NotFoundException("Invitation not found")

    _, member = await get_workspace_member(inv.workspace_id, current_user, db)
    require_permission(member, PermissionCode.MEMBER_INVITE)

    if inv.status != "PENDING":
        raise BadRequestException("Only pending invitations can be revoked")

    inv.status = "REVOKED"
    await record_activity(
        db,
        workspace_id=inv.workspace_id,
        actor_id=current_user.id,
        action="INVITATION_REVOKED",
        entity_type="INVITATION",
        entity_id=inv.id,
    )
    await db.commit()
    return {"message": "Invitation revoked"}
