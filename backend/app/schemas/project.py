from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: Optional[str] = None
    priority: str = Field(default="MEDIUM", pattern="^(LOW|MEDIUM|HIGH|URGENT)$")
    deadline: Optional[datetime] = None
    manager_id: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|COMPLETED|ARCHIVED)$")
    priority: Optional[str] = Field(default=None, pattern="^(LOW|MEDIUM|HIGH|URGENT)$")
    deadline: Optional[datetime] = None
    manager_id: Optional[str] = None


class ProjectResponse(BaseModel):
    id: str
    workspace_id: str
    name: str
    description: Optional[str] = None
    status: str
    priority: str
    deadline: Optional[datetime] = None
    manager_id: Optional[str] = None
    created_by_id: str
    is_archived: bool
    task_count: int = 0
    completed_task_count: int = 0
    progress_percent: float = 0.0
    created_at: datetime

    model_config = {"from_attributes": True}


class ProjectMemberAdd(BaseModel):
    user_id: str
    role: str = Field(default="MEMBER", pattern="^(MANAGER|MEMBER)$")


class ProjectMemberResponse(BaseModel):
    id: str
    project_id: str
    user_id: str
    full_name: str
    email: str
    role: str
