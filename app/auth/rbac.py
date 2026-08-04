"""
Central role/permission matrix. Every router should express access control
in terms of these permission strings rather than checking role names
directly, so the matrix stays the single source of truth.
"""
from enum import Enum


class Role(str, Enum):
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


# permission -> set of roles that hold it
PERMISSIONS = {
    "documents:read":   {Role.ADMIN, Role.EDITOR, Role.VIEWER},
    "documents:write":  {Role.ADMIN, Role.EDITOR},
    "documents:delete": {Role.ADMIN, Role.EDITOR},
    "search:read":      {Role.ADMIN, Role.EDITOR, Role.VIEWER},
    "rag:use":          {Role.ADMIN, Role.EDITOR, Role.VIEWER},
    "members:manage":   {Role.ADMIN},
    "workspace:delete":  {Role.ADMIN},
    "workspace:update":  {Role.ADMIN},
}


def role_has_permission(role: str, permission: str) -> bool:
    try:
        role_enum = Role(role)
    except ValueError:
        return False
    allowed_roles = PERMISSIONS.get(permission, set())
    return role_enum in allowed_roles
