from enum import Enum


class WorkspaceRole(str, Enum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    MANAGER = "MANAGER"
    MEMBER = "MEMBER"


class PermissionCode(str, Enum):
    WORKSPACE_MANAGE = "workspace:manage"
    WORKSPACE_ARCHIVE = "workspace:archive"
    MEMBER_INVITE = "member:invite"
    MEMBER_REMOVE = "member:remove"
    MEMBER_ROLE_UPDATE = "member:role_update"
    PROJECT_CREATE = "project:create"
    PROJECT_DELETE = "project:delete"
    PROJECT_UPDATE = "project:update"
    TASK_ASSIGN = "task:assign"
    TASK_UPDATE = "task:update"
    TASK_DELETE = "task:delete"
    COMMENT_CREATE = "comment:create"
    ANALYTICS_VIEW_FULL = "analytics:view_full"
    ANALYTICS_VIEW_LIMITED = "analytics:view_limited"
    AUDIT_VIEW = "audit:view"


ROLE_PERMISSIONS: dict[WorkspaceRole, set[PermissionCode]] = {
    WorkspaceRole.OWNER: set(PermissionCode),
    WorkspaceRole.ADMIN: {
        PermissionCode.WORKSPACE_MANAGE,  # Limited (cannot archive/delete workspace)
        PermissionCode.MEMBER_INVITE,
        PermissionCode.MEMBER_REMOVE,
        PermissionCode.MEMBER_ROLE_UPDATE,
        PermissionCode.PROJECT_CREATE,
        PermissionCode.PROJECT_DELETE,
        PermissionCode.PROJECT_UPDATE,
        PermissionCode.TASK_ASSIGN,
        PermissionCode.TASK_UPDATE,
        PermissionCode.TASK_DELETE,
        PermissionCode.COMMENT_CREATE,
        PermissionCode.ANALYTICS_VIEW_FULL,
        PermissionCode.ANALYTICS_VIEW_LIMITED,
        PermissionCode.AUDIT_VIEW,
    },
    WorkspaceRole.MANAGER: {
        PermissionCode.MEMBER_INVITE,
        PermissionCode.PROJECT_CREATE,
        PermissionCode.PROJECT_UPDATE,
        PermissionCode.TASK_ASSIGN,
        PermissionCode.TASK_UPDATE,
        PermissionCode.COMMENT_CREATE,
        PermissionCode.ANALYTICS_VIEW_FULL,
        PermissionCode.ANALYTICS_VIEW_LIMITED,
    },
    WorkspaceRole.MEMBER: {
        PermissionCode.TASK_UPDATE,  # Limited to assigned tasks or project tasks per policy
        PermissionCode.COMMENT_CREATE,
        PermissionCode.ANALYTICS_VIEW_LIMITED,
    },
}


def has_permission(role: str, permission: PermissionCode) -> bool:
    try:
        role_enum = WorkspaceRole(role.upper())
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS.get(role_enum, set())
