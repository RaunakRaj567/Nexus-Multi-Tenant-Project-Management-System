import os
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.tasks import get_authorized_task
from app.core.config import settings
from app.core.exceptions import BadRequestException, ForbiddenException, NotFoundException
from app.database.session import get_db
from app.models.comment import TaskAttachment, TaskComment
from app.models.user import User
from app.models.workspace import WorkspaceMember
from app.permissions.policies import get_current_user, require_permission
from app.permissions.roles import PermissionCode
from app.schemas.task import AttachmentResponse, CommentCreate, CommentResponse, CommentUpdate
from app.services.notification_service import create_notification, record_activity
from app.websocket.events import EventType, build_event
from app.websocket.manager import ws_manager

router = APIRouter(tags=["Comments & Attachments"])

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/webp",
    "text/plain",
    "text/csv",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".txt", ".csv", ".docx"}


def _validate_magic_bytes(content: bytes, ext: str) -> bool:
    if ext == ".pdf":
        return content.startswith(b"%PDF-")
    if ext == ".png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in {".jpg", ".jpeg"}:
        return content.startswith(b"\xff\xd8\xff")
    if ext == ".webp":
        return content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    if ext in {".txt", ".csv"}:
        return b"\x00" not in content[:1024]
    if ext == ".docx":
        return content.startswith(b"PK\x03\x04")
    return False


@router.post("/tasks/{task_id}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
async def add_comment(
    task_id: str,
    payload: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task, member = await get_authorized_task(task_id, current_user, db)
    require_permission(member, PermissionCode.COMMENT_CREATE)

    comment = TaskComment(
        workspace_id=task.workspace_id,
        task_id=task.id,
        author_id=current_user.id,
        parent_comment_id=payload.parent_comment_id,
        content=payload.content.strip(),
    )
    db.add(comment)
    await db.flush()

    # Detect @mentions by email or full name prefix
    mentions = set(re.findall(r"@([A-Za-z0-9_.+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9-.]+)", comment.content))
    if mentions:
        ws_users = await db.execute(
            select(User)
            .join(WorkspaceMember, WorkspaceMember.user_id == User.id)
            .where(WorkspaceMember.workspace_id == task.workspace_id, User.email.in_(mentions))
        )
        for u in ws_users.scalars().all():
            if u.id != current_user.id:
                await create_notification(
                    db,
                    user_id=u.id,
                    workspace_id=task.workspace_id,
                    event_type="COMMENT_MENTION",
                    title=f"Mentioned in {task.title}",
                    message=f"{current_user.full_name} mentioned you: {comment.content[:100]}",
                    entity_type="TASK",
                    entity_id=task.id,
                )

    await record_activity(
        db,
        workspace_id=task.workspace_id,
        actor_id=current_user.id,
        action="COMMENT_CREATED",
        entity_type="TASK_COMMENT",
        entity_id=comment.id,
        new_values={"task_id": task.id},
    )
    await db.commit()
    await db.refresh(comment)

    resp = CommentResponse(
        id=comment.id,
        task_id=comment.task_id,
        author_id=comment.author_id,
        author_name=current_user.full_name,
        parent_comment_id=comment.parent_comment_id,
        content=comment.content,
        is_deleted=comment.is_deleted,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
    )
    await ws_manager.broadcast_to_project(
        task.project_id,
        build_event(
            EventType.COMMENT_CREATED,
            workspace_id=task.workspace_id,
            project_id=task.project_id,
            task_id=task.id,
            payload={"comment": resp.model_dump(mode="json")},
        ),
    )
    return resp


@router.get("/tasks/{task_id}/comments", response_model=list[CommentResponse])
async def list_comments(
    task_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_authorized_task(task_id, current_user, db)
    res = await db.execute(
        select(TaskComment, User.full_name)
        .join(User, User.id == TaskComment.author_id)
        .where(TaskComment.task_id == task_id, TaskComment.is_deleted == False)  # noqa: E712
        .order_by(TaskComment.created_at.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return [
        CommentResponse(
            id=c.id,
            task_id=c.task_id,
            author_id=c.author_id,
            author_name=author_name,
            parent_comment_id=c.parent_comment_id,
            content=c.content,
            is_deleted=c.is_deleted,
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c, author_name in res.all()
    ]


@router.patch("/comments/{comment_id}", response_model=CommentResponse)
async def edit_comment(
    comment_id: str,
    payload: CommentUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(TaskComment).where(TaskComment.id == comment_id, TaskComment.is_deleted == False))  # noqa: E712
    comment = res.scalar_one_or_none()
    if not comment:
        raise NotFoundException("Comment not found")
    await get_authorized_task(comment.task_id, current_user, db)
    if comment.author_id != current_user.id:
        raise ForbiddenException("You can only edit your own comments")

    comment.content = payload.content.strip()
    await db.commit()
    await db.refresh(comment)
    return CommentResponse(
        id=comment.id,
        task_id=comment.task_id,
        author_id=comment.author_id,
        author_name=current_user.full_name,
        parent_comment_id=comment.parent_comment_id,
        content=comment.content,
        is_deleted=comment.is_deleted,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
    )


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_comment(
    comment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(TaskComment).where(TaskComment.id == comment_id, TaskComment.is_deleted == False))  # noqa: E712
    comment = res.scalar_one_or_none()
    if not comment:
        raise NotFoundException("Comment not found")
    await get_authorized_task(comment.task_id, current_user, db)
    if comment.author_id != current_user.id:
        raise ForbiddenException("You can only delete your own comments")
    comment.is_deleted = True
    await db.commit()


@router.post("/tasks/{task_id}/attachments", response_model=AttachmentResponse, status_code=status.HTTP_201_CREATED)
async def upload_attachment(
    task_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task, member = await get_authorized_task(task_id, current_user, db)
    require_permission(member, PermissionCode.TASK_UPDATE)

    original_name = os.path.basename(file.filename or "upload")
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise BadRequestException(f"Unsupported file extension: {ext}")
    if file.content_type and file.content_type not in ALLOWED_MIME_TYPES:
        raise BadRequestException(f"Unsupported content type: {file.content_type}")

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) == 0 or len(content) > max_bytes:
        raise BadRequestException(f"File size must be between 1 byte and {settings.MAX_UPLOAD_SIZE_MB} MB")

    if not _validate_magic_bytes(content, ext):
        raise BadRequestException("File content does not match its declared extension")

    storage_key = f"tasks/{task.id}/{uuid.uuid4().hex}{ext}"
    upload_root = Path(settings.LOCAL_UPLOAD_DIR)
    dest_path = upload_root / storage_key
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_bytes(content)

    attachment = TaskAttachment(
        workspace_id=task.workspace_id,
        task_id=task.id,
        uploaded_by_id=current_user.id,
        filename=original_name,
        content_type=file.content_type or "application/octet-stream",
        size_bytes=len(content),
        storage_key=storage_key,
    )
    db.add(attachment)
    await record_activity(
        db,
        workspace_id=task.workspace_id,
        actor_id=current_user.id,
        action="ATTACHMENT_UPLOADED",
        entity_type="TASK_ATTACHMENT",
        entity_id=attachment.id,
        new_values={"filename": original_name, "size_bytes": len(content)},
    )
    await db.commit()
    await db.refresh(attachment)
    return AttachmentResponse(
        id=attachment.id,
        task_id=attachment.task_id,
        filename=attachment.filename,
        content_type=attachment.content_type,
        size_bytes=attachment.size_bytes,
        uploaded_by_id=attachment.uploaded_by_id,
        created_at=attachment.created_at,
    )


@router.get("/tasks/{task_id}/attachments", response_model=list[AttachmentResponse])
async def list_attachments(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_authorized_task(task_id, current_user, db)
    res = await db.execute(
        select(TaskAttachment)
        .where(TaskAttachment.task_id == task_id)
        .order_by(TaskAttachment.created_at.desc())
    )
    return [
        AttachmentResponse(
            id=a.id,
            task_id=a.task_id,
            filename=a.filename,
            content_type=a.content_type,
            size_bytes=a.size_bytes,
            uploaded_by_id=a.uploaded_by_id,
            created_at=a.created_at,
        )
        for a in res.scalars().all()
    ]


@router.get("/attachments/{attachment_id}/download")
async def download_attachment(
    attachment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(TaskAttachment).where(TaskAttachment.id == attachment_id))
    att = res.scalar_one_or_none()
    if not att:
        raise NotFoundException("Attachment not found")
    await get_authorized_task(att.task_id, current_user, db)

    file_path = Path(settings.LOCAL_UPLOAD_DIR) / att.storage_key
    if not file_path.exists():
        raise NotFoundException("Stored file not found")
    return FileResponse(path=str(file_path), filename=att.filename, media_type=att.content_type)


@router.delete("/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_attachment(
    attachment_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(TaskAttachment).where(TaskAttachment.id == attachment_id))
    att = res.scalar_one_or_none()
    if not att:
        raise NotFoundException("Attachment not found")
    _, member = await get_authorized_task(att.task_id, current_user, db)
    require_permission(member, PermissionCode.TASK_UPDATE)

    file_path = Path(settings.LOCAL_UPLOAD_DIR) / att.storage_key
    if file_path.exists():
        file_path.unlink()
    await db.delete(att)
    await db.commit()
