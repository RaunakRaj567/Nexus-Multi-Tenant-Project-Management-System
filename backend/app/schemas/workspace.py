from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None
    logo_url: Optional[str] = None


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = None
    logo_url: Optional[str] = None
    default_task_statuses: Optional[list[str]] = None


class WorkspaceResponse(BaseModel):
    id: str
    name: str
    slug: str
    description: Optional[str] = None
    logo_url: Optional[str] = None
    owner_id: str
    is_archived: bool
    role: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class WorkspaceMemberResponse(BaseModel):
    id: str
    user_id: str
    email: str
    full_name: str
    role: str
    created_at: datetime


class MemberRoleUpdate(BaseModel):
    role: str = Field(pattern="^(OWNER|ADMIN|MANAGER|MEMBER)$")


class InvitationCreate(BaseModel):
    email: EmailStr
    role: str = Field(default="MEMBER", pattern="^(ADMIN|MANAGER|MEMBER)$")


class InvitationResponse(BaseModel):
    id: str
    workspace_id: str
    email: str
    role: str
    status: str
    expires_at: datetime
    created_at: datetime
    raw_token: Optional[str] = None  # Provided on creation in dev/test

    model_config = {"from_attributes": True}


class InvitationInspectResponse(BaseModel):
    id: str
    workspace_id: str
    workspace_name: str
    email: str
    role: str
    status: str
    expires_at: datetime
