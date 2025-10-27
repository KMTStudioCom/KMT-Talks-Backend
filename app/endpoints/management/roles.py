"""
get all roles
get all permissions for roles
get all permission
add permission to role
remove permission from role
update permission for role
頻道成員／管理員的新增和刪除
頻道成員名單
超級管理員新增刪除
超級管理員名單
"""

from fastapi import APIRouter, Depends
from pydantic import PositiveInt

from app.utils.access.schemas import User_Data
from app.utils.logger import logger
from app.utils.access import verify_token, Token_Data, verify_permission
from app.utils import errors as general_errors
from app.utils.supabase import user_info_db, user_roles_db

from app.endpoints.activity.services import get_user_started_course_view_logs_by_uid

# from .schemas import ()
# from .services import (
#     get_all_users_info_with_offset_and_limit,
# )

router = APIRouter()
role_management_logger = logger.getChild("role management")


@router.get("/todo/all", tags=["management", "admin"])
def get_all_roles(
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves a paginated list of all roles. (Placeholder)

    Functionality:
    - This is a placeholder endpoint for future implementation.

    Parameters:
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`ROLE_MANAGEMENT`).

    Returns:
    - `False` as a placeholder.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "ROLE_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    return False


@router.get("/todo/{role_name}", tags=["management", "admin"])
def get_role_info(role_name: str, token_payload: User_Data = Depends(verify_token)):
    """
    Retrieves detailed information and permissions for a specific role. (Placeholder)

    Functionality:
    - This is a placeholder endpoint for future implementation.

    Parameters:
    - role_name: The name of the role to retrieve.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`ROLE_MANAGEMENT`).

    Returns:
    - `False` as a placeholder.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "ROLE_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    return False


@router.get("/todo/permission", tags=["management", "admin"])
def get_all_permissions(
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves a paginated list of all available permissions. (Placeholder)

    Functionality:
    - This is a placeholder endpoint for future implementation.

    Parameters:
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`ROLE_MANAGEMENT`).

    Returns:
    - `False` as a placeholder.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "ROLE_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    return False


@router.post("/todo/{role_name}/update", tags=["management", "admin"])
def update_role_permissions(
    role_name: str,
    permissions: list[str],
    token_payload: User_Data = Depends(verify_token),
):
    """
    Updates the permissions associated with a role. (Placeholder)

    Functionality:
    - This is a placeholder endpoint for future implementation.

    Parameters:
    - role_name: The name of the role to update.
    - permissions: A list of permission names to assign to the role.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`ROLE_MANAGEMENT`).

    Returns:
    - `False` as a placeholder.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "ROLE_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    return False


@router.post("/todo/add", tags=["management", "admin"])
def add_role(
    role_name: str,
    permissions: list[str],
    token_payload: User_Data = Depends(verify_token),
):
    """
    Adds a new role with a specified set of permissions. (Placeholder)

    Functionality:
    - This is a placeholder endpoint for future implementation.

    Parameters:
    - role_name: The name of the new role to create.
    - permissions: A list of permission names to assign to the new role.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`ROLE_MANAGEMENT`).

    Returns:
    - `False` as a placeholder.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "ROLE_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    return False
