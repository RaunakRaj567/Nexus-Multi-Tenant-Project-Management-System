import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException, UnauthorizedException
from app.core.security import decode_token
from app.database.session import get_db
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember
from app.permissions.roles import PermissionCode, has_permission

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise UnauthorizedException("Authentication credentials were not provided")
    try:
        payload = decode_token(credentials.credentials)
    except jwt.PyJWTError:
        raise UnauthorizedException("Invalid or expired access token")

    if payload.get("type") != "access" or not payload.get("sub"):
        raise UnauthorizedException("Invalid token type")

    result = await db.execute(select(User).where(User.id == payload["sub"]))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise UnauthorizedException("User not found or inactive")
    return user


async def get_workspace_member(
    workspace_id: str,
    user: User,
    db: AsyncSession,
) -> tuple[Workspace, WorkspaceMember]:
    ws_res = await db.execute(
        select(Workspace).where(Workspace.id == workspace_id, Workspace.is_archived == False)  # noqa: E712
    )
    workspace = ws_res.scalar_one_or_none()
    if not workspace:
        raise NotFoundException("Workspace not found")

    mem_res = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user.id,
        )
    )
    member = mem_res.scalar_one_or_none()
    if not member:
        # Return 404 to avoid leaking existence of another tenant's workspace
        raise NotFoundException("Workspace not found")
    return workspace, member


def require_permission(member: WorkspaceMember, permission: PermissionCode) -> None:
    if not has_permission(member.role, permission):
        raise ForbiddenException(f"Missing required permission: {permission.value}")
