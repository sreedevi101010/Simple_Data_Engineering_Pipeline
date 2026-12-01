
from fastapi import Depends, HTTPException, status

from auth import get_current_user


# ==========================================
# 1. ROLE HIERARCHY
# ==========================================

ROLE_INHERITANCE = {
    "UPLOADER": [],

    "DATA_ANALYST": [],

    "DATA_ENGINEER": [
        "UPLOADER",
        "DATA_ANALYST"
    ],

    "ADMIN": [
        "DATA_ENGINEER"
    ]
}


# ==========================================
# 2. DIRECT PERMISSIONS
# ==========================================

ROLE_PERMISSIONS = {
    "UPLOADER": {
        "upload_csv"
    },

    "DATA_ANALYST": {
        "read_silver",
        "read_gold"
    },

    "DATA_ENGINEER": {
        "read_bronze",
        "trigger_ingestion",
        "transform_silver",
        "transform_gold"
    },

    "ADMIN": {
        "manage_users",
        "manage_roles"
    }
}


# ==========================================
# 3. RESOLVE INHERITED PERMISSIONS
# ==========================================

def get_role_permissions(role: str) -> set:
    role = role.upper()

    if role not in ROLE_PERMISSIONS:
        return set()

    permissions = set(ROLE_PERMISSIONS[role])

    for parent_role in ROLE_INHERITANCE[role]:
        permissions.update(
            get_role_permissions(parent_role)
        )

    return permissions


# ==========================================
# 4. CHECK PERMISSION
# ==========================================

def has_permission(role: str, permission: str) -> bool:
    permissions = get_role_permissions(role)

    return permission in permissions


# ==========================================
# 5. FASTAPI RBAC DEPENDENCY
# ==========================================

def require_permission(permission: str):

    def permission_checker(
        current_user: dict = Depends(get_current_user)
    ):

        user_role = current_user.get("role", "").upper()

        if not has_permission(user_role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user_role}' does not have permission: {permission}"
            )

        return current_user

    return permission_checker
