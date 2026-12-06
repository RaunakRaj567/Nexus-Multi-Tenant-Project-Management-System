from app.core.security import create_access_token, decode_token, hash_password, verify_password
from app.permissions.roles import PermissionCode, WorkspaceRole, has_permission


def test_argon2id_password_hashing():
    raw = "SuperSecretPass123!"
    hashed = hash_password(raw)
    assert hashed != raw
    assert hashed.startswith("$argon2")
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_jwt_access_token_roundtrip():
    token = create_access_token("user-123")
    decoded = decode_token(token)
    assert decoded["sub"] == "user-123"
    assert decoded["type"] == "access"


def test_rbac_permission_matrix():
    assert has_permission(WorkspaceRole.OWNER, PermissionCode.WORKSPACE_ARCHIVE) is True
    assert has_permission(WorkspaceRole.ADMIN, PermissionCode.WORKSPACE_ARCHIVE) is False
    assert has_permission(WorkspaceRole.ADMIN, PermissionCode.MEMBER_INVITE) is True
    assert has_permission(WorkspaceRole.MANAGER, PermissionCode.PROJECT_CREATE) is True
    assert has_permission(WorkspaceRole.MANAGER, PermissionCode.MEMBER_REMOVE) is False
    assert has_permission(WorkspaceRole.MEMBER, PermissionCode.PROJECT_CREATE) is False
    assert has_permission(WorkspaceRole.MEMBER, PermissionCode.TASK_UPDATE) is True
    assert has_permission(WorkspaceRole.MEMBER, PermissionCode.COMMENT_CREATE) is True
