import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    ForbiddenException,
    RateLimitException,
    UnauthorizedException,
)
from app.core.redis_client import cache_client
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.database.session import get_db
from app.models.comment import TaskComment
from app.models.notification import ActivityLog, Notification
from app.models.project import Project, ProjectMember
from app.models.task import Task, TaskAssignee
from app.models.user import RefreshToken, User
from app.models.workspace import Workspace, WorkspaceMember
from app.permissions.policies import get_current_user
from app.schemas.user import (
    AuthTokensResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    RefreshTokenRequest,
    ResetPasswordRequest,
    SessionResponse,
    UserLogin,
    UserRegister,
    UserResponse,
    VerifyEmailRequest,
)
from app.workers.tasks import enqueue_email

router = APIRouter(prefix="/auth", tags=["Authentication"])


async def _enforce_rate_limit(request: Request, bucket: str, limit: int = 20, window: int = 60) -> None:
    client_ip = request.client.host if request.client else "unknown"
    allowed = await cache_client.check_rate_limit(f"rl:{bucket}:{client_ip}", limit, window)
    if not allowed:
        raise RateLimitException()


async def _issue_session_tokens(
    db: AsyncSession,
    user: User,
    request: Request,
    verification_token: str | None = None,
) -> AuthTokensResponse:
    session_id = secrets.token_hex(16)
    access_token = create_access_token(user.id)
    refresh_token, expires_at = create_refresh_token(user.id, session_id)

    db_token = RefreshToken(
        user_id=user.id,
        session_id=session_id,
        token_hash=hash_token(refresh_token),
        user_agent=request.headers.get("user-agent", "")[:255],
        ip_address=request.client.host if request.client else None,
        expires_at=expires_at,
    )
    db.add(db_token)
    await db.commit()

    return AuthTokensResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
        verification_token=verification_token,
    )


@router.post("/register", response_model=AuthTokensResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegister, request: Request, db: AsyncSession = Depends(get_db)):
    await _enforce_rate_limit(request, "register", limit=15, window=60)

    existing = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none():
        raise ConflictException("An account with this email already exists")

    raw_verify_token = generate_secure_token()
    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        is_verified=False,
        verification_token_hash=hash_token(raw_verify_token),
    )
    db.add(user)
    await db.flush()

    enqueue_email(
        user.email,
        "Verify your Nexus account",
        f"Your verification token is: {raw_verify_token}",
    )
    return await _issue_session_tokens(db, user, request, verification_token=raw_verify_token)


@router.post("/login", response_model=AuthTokensResponse)
async def login(payload: UserLogin, request: Request, db: AsyncSession = Depends(get_db)):
    await _enforce_rate_limit(request, "login", limit=20, window=60)

    result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = result.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise UnauthorizedException("Invalid email or password")
    if not user.is_active:
        raise UnauthorizedException("Account is deactivated")

    return await _issue_session_tokens(db, user, request)


@router.post("/refresh", response_model=AuthTokensResponse)
async def refresh_tokens(payload: RefreshTokenRequest, request: Request, db: AsyncSession = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token)
    except jwt.PyJWTError:
        raise UnauthorizedException("Invalid or expired refresh token")

    if decoded.get("type") != "refresh":
        raise UnauthorizedException("Invalid token type")

    token_digest = hash_token(payload.refresh_token)
    res = await db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_digest))
    stored = res.scalar_one_or_none()
    if not stored:
        raise UnauthorizedException("Refresh token not found")

    if stored.revoked_at is not None:
        # Refresh token reuse detected: revoke entire session family
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.session_id == stored.session_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(timezone.utc))
        )
        await db.commit()
        raise UnauthorizedException("Refresh token has been revoked")

    expires_at = stored.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise UnauthorizedException("Refresh token has expired")

    user_res = await db.execute(select(User).where(User.id == stored.user_id))
    user = user_res.scalar_one_or_none()
    if not user or not user.is_active:
        raise UnauthorizedException("User not found or inactive")

    # Rotate refresh token
    stored.revoked_at = datetime.now(timezone.utc)
    new_access = create_access_token(user.id)
    new_refresh, new_exp = create_refresh_token(user.id, stored.session_id)
    db.add(
        RefreshToken(
            user_id=user.id,
            session_id=stored.session_id,
            token_hash=hash_token(new_refresh),
            user_agent=request.headers.get("user-agent", "")[:255],
            ip_address=request.client.host if request.client else None,
            expires_at=new_exp,
        )
    )
    await db.commit()

    return AuthTokensResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    payload: RefreshTokenRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    token_digest = hash_token(payload.refresh_token)
    res = await db.execute(
        select(RefreshToken).where(
            RefreshToken.token_hash == token_digest,
            RefreshToken.user_id == current_user.id,
        )
    )
    stored = res.scalar_one_or_none()
    if stored and stored.revoked_at is None:
        stored.revoked_at = datetime.now(timezone.utc)
        await db.commit()


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/verify-email")
async def verify_email(payload: VerifyEmailRequest, db: AsyncSession = Depends(get_db)):
    digest = hash_token(payload.token)
    res = await db.execute(select(User).where(User.verification_token_hash == digest))
    user = res.scalar_one_or_none()
    if not user:
        raise BadRequestException("Invalid verification token")
    user.is_verified = True
    user.verification_token_hash = None
    await db.commit()
    return {"message": "Email verified successfully"}


@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest, request: Request, db: AsyncSession = Depends(get_db)):
    await _enforce_rate_limit(request, "forgot_pw", limit=10, window=60)
    res = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = res.scalar_one_or_none()
    if user:
        raw_reset = generate_secure_token()
        user.reset_token_hash = hash_token(raw_reset)
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        await db.commit()
        enqueue_email(user.email, "Reset your Nexus password", f"Reset token: {raw_reset}")
    return {"message": "If an account exists for that email, a password reset link has been sent."}


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    digest = hash_token(payload.token)
    res = await db.execute(select(User).where(User.reset_token_hash == digest))
    user = res.scalar_one_or_none()
    if not user or not user.reset_token_expires_at:
        raise BadRequestException("Invalid or expired reset token")
    exp = user.reset_token_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise BadRequestException("Reset token has expired")

    user.hashed_password = hash_password(payload.new_password)
    user.reset_token_hash = None
    user.reset_token_expires_at = None
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(timezone.utc))
    )
    await db.commit()
    return {"message": "Password reset successfully"}


@router.post("/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise BadRequestException("Current password is incorrect")
    current_user.hashed_password = hash_password(payload.new_password)
    await db.commit()
    return {"message": "Password updated successfully"}


@router.get("/sessions", response_model=list[SessionResponse])
async def list_sessions(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    now = datetime.now(timezone.utc)
    res = await db.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == current_user.id,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > now,
        )
    )
    tokens = res.scalars().all()
    return [
        SessionResponse(
            session_id=t.session_id,
            user_agent=t.user_agent,
            ip_address=t.ip_address,
            created_at=t.created_at,
            expires_at=t.expires_at,
        )
        for t in tokens
    ]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == current_user.id,
            RefreshToken.session_id == session_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(timezone.utc))
    )
    await db.commit()


@router.post("/deactivate", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_account(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    current_user.is_active = False
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == current_user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(timezone.utc))
    )
    await db.commit()


@router.post("/demo", response_model=AuthTokensResponse)
async def start_demo_session(request: Request, db: AsyncSession = Depends(get_db)):
    """Provision or reuse a realistic demo workspace session with zero sign-in required."""
    demo_email = "demo@nexus.app"
    res = await db.execute(select(User).where(User.email == demo_email))
    demo_user = res.scalar_one_or_none()

    if not demo_user:
        demo_user = User(
            email=demo_email,
            full_name="Jordan Taylor",
            hashed_password=hash_password(secrets.token_urlsafe(24)),
            is_verified=True,
            is_active=True,
        )
        db.add(demo_user)
        await db.flush()

        # Seed teammates
        teammates = [
            ("maya@nexus.app", "Maya Lin", "ADMIN"),
            ("liam@nexus.app", "Liam O'Connor", "MANAGER"),
            ("priya@nexus.app", "Priya Nair", "MEMBER"),
        ]
        teammate_users: list[tuple[User, str]] = []
        for email, name, role in teammates:
            u_res = await db.execute(select(User).where(User.email == email))
            u = u_res.scalar_one_or_none()
            if not u:
                u = User(
                    email=email,
                    full_name=name,
                    hashed_password=hash_password(secrets.token_urlsafe(24)),
                    is_verified=True,
                    is_active=True,
                )
                db.add(u)
                await db.flush()
            teammate_users.append((u, role))

        ws = Workspace(
            name="Acme Engineering",
            slug=f"acme-engineering-{secrets.token_hex(3)}",
            description="Core product, infrastructure, and security operations workspace.",
            owner_id=demo_user.id,
        )
        db.add(ws)
        await db.flush()

        db.add(WorkspaceMember(workspace_id=ws.id, user_id=demo_user.id, role="OWNER"))
        for u, role in teammate_users:
            db.add(WorkspaceMember(workspace_id=ws.id, user_id=u.id, role=role))

        now = datetime.now(timezone.utc)
        p1 = Project(
            workspace_id=ws.id,
            name="Platform v2.0 Migration",
            description="Multi-tenant query isolation, Redis caching, and WebSocket event bus.",
            status="ACTIVE",
            priority="HIGH",
            deadline=now + timedelta(days=14),
            manager_id=demo_user.id,
            created_by_id=demo_user.id,
        )
        p2 = Project(
            workspace_id=ws.id,
            name="SOC2 Security Hardening",
            description="Argon2id rotation, audit trail retention, and S3 signed URLs.",
            status="ACTIVE",
            priority="URGENT",
            deadline=now + timedelta(days=7),
            manager_id=teammate_users[0][0].id,
            created_by_id=demo_user.id,
        )
        db.add_all([p1, p2])
        await db.flush()

        for proj in (p1, p2):
            db.add(ProjectMember(project_id=proj.id, user_id=demo_user.id, role="MANAGER"))
            for u, _ in teammate_users:
                db.add(ProjectMember(project_id=proj.id, user_id=u.id, role="MEMBER"))

        seed_tasks = [
            (p1.id, "Implement tenant-scoped repository guards", "COMPLETED", "HIGH", teammate_users[2][0].id, now - timedelta(days=1)),
            (p1.id, "Add Redis Pub/Sub fan-out for WebSockets", "IN_REVIEW", "URGENT", teammate_users[2][0].id, None),
            (p1.id, "Optimize Kanban drag-and-drop optimistic rollback", "IN_PROGRESS", "MEDIUM", teammate_users[2][0].id, None),
            (p1.id, "Configure Alembic migration pipeline in CI", "TODO", "LOW", teammate_users[2][0].id, None),
            (p2.id, "Enforce magic-byte validation on task uploads", "COMPLETED", "URGENT", teammate_users[2][0].id, now - timedelta(days=2)),
            (p2.id, "Audit refresh token reuse revocation", "IN_PROGRESS", "HIGH", teammate_users[2][0].id, None),
        ]
        for proj_id, title, t_status, prio, assignee_id, comp_at in seed_tasks:
            t = Task(
                workspace_id=ws.id,
                project_id=proj_id,
                title=title,
                status=t_status,
                priority=prio,
                created_by_id=demo_user.id,
                completed_at=comp_at,
                deadline=now + timedelta(days=5),
            )
            db.add(t)
            await db.flush()
            db.add(TaskAssignee(task_id=t.id, user_id=assignee_id))
            if t_status == "IN_REVIEW":
                db.add(
                    TaskComment(
                        workspace_id=ws.id,
                        task_id=t.id,
                        author_id=teammate_users[0][0].id,
                        content="Verified cross-instance Pub/Sub delivery under load. Ready for final sign-off.",
                    )
                )

        db.add(
            ActivityLog(
                workspace_id=ws.id,
                actor_id=demo_user.id,
                action="WORKSPACE_CREATED",
                entity_type="WORKSPACE",
                entity_id=ws.id,
                new_values='{"name": "Acme Engineering"}',
            )
        )
        db.add(
            Notification(
                workspace_id=ws.id,
                user_id=demo_user.id,
                event_type="TASK_ASSIGNED",
                title="Welcome to Nexus Live Demo",
                message="You are exploring Acme Engineering as Workspace Owner. No sign-in required.",
                entity_type="WORKSPACE",
                entity_id=ws.id,
            )
        )
        await db.commit()

    return await _issue_session_tokens(db, demo_user, request)


class DemoSwitchUserRequest(BaseModel):
    user_id: str
    workspace_id: str | None = None


@router.post("/demo/switch-user", response_model=AuthTokensResponse)
async def demo_switch_user(
    payload: DemoSwitchUserRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Switch active demo identity to any workspace member (development/demo only)."""
    if settings.ENVIRONMENT == "production":
        raise ForbiddenException("Demo user switching is disabled in production")

    res = await db.execute(select(User).where(User.id == payload.user_id, User.is_active == True))  # noqa: E712
    target_user = res.scalar_one_or_none()
    if not target_user:
        raise BadRequestException("Target user not found")

    if payload.workspace_id:
        mem_res = await db.execute(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == payload.workspace_id,
                WorkspaceMember.user_id == target_user.id,
            )
        )
        if not mem_res.scalar_one_or_none():
            raise BadRequestException("User is not a member of the selected workspace")

    return await _issue_session_tokens(db, target_user, request)
