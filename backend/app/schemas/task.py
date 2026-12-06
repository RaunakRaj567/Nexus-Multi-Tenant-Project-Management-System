from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    status: str = Field(default="TODO", pattern="^(TODO|IN_PROGRESS|IN_REVIEW|COMPLETED)$")
    priority: str = Field(default="MEDIUM", pattern="^(LOW|MEDIUM|HIGH|URGENT)$")
    assignment_mode: str = Field(default="ASSIGNED", pattern="^(ASSIGNED|COLLABORATION|OPEN_TO_ALL)$")
    deadline: Optional[datetime] = None
    parent_task_id: Optional[str] = None
    assignee_ids: list[str] = Field(default_factory=list)


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = None
    priority: Optional[str] = Field(default=None, pattern="^(LOW|MEDIUM|HIGH|URGENT)$")
    deadline: Optional[datetime] = None


class TaskStatusUpdate(BaseModel):
    status: str = Field(pattern="^(TODO|IN_PROGRESS|IN_REVIEW|COMPLETED)$")
    position: Optional[int] = None


class TaskAssignRequest(BaseModel):
    user_ids: list[str] = Field(default_factory=list)
    assignment_mode: str = Field(default="ASSIGNED", pattern="^(ASSIGNED|COLLABORATION|OPEN_TO_ALL)$")


class LabelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=48)
    color: str = Field(default="#6366f1", max_length=24)


class LabelResponse(BaseModel):
    id: str
    name: str
    color: str
    model_config = {"from_attributes": True}


class TaskAssigneeInfo(BaseModel):
    user_id: str
    full_name: str
    email: str


class TaskResponse(BaseModel):
    id: str
    workspace_id: str
    project_id: str
    parent_task_id: Optional[str] = None
    title: str
    description: Optional[str] = None
    status: str
    priority: str
    assignment_mode: str = "ASSIGNED"
    position: int
    deadline: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_by_id: str
    assignees: list[TaskAssigneeInfo] = Field(default_factory=list)
    labels: list[LabelResponse] = Field(default_factory=list)
    subtask_count: int = 0
    comment_count: int = 0
    attachment_count: int = 0
    created_at: datetime
    updated_at: datetime


class PaginatedTasksResponse(BaseModel):
    items: list[TaskResponse]
    total: int
    page: int
    page_size: int


class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    parent_comment_id: Optional[str] = None


class CommentUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)


class CommentResponse(BaseModel):
    id: str
    task_id: str
    author_id: str
    author_name: str
    parent_comment_id: Optional[str] = None
    content: str
    is_deleted: bool
    created_at: datetime
    updated_at: datetime


class AttachmentResponse(BaseModel):
    id: str
    task_id: str
    filename: str
    content_type: str
    size_bytes: int
    uploaded_by_id: str
    created_at: datetime
