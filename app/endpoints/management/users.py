"""
取得所有 user info - done
disable user 
enable user
delete user
update user info


get all user roles
add user to role
remove
update

"""

from typing import List, Union
from fastapi import APIRouter, Depends
from pydantic import PositiveInt

from app.utils.access.schemas import User_Data
from app.utils.logger import logger
from app.utils.access import verify_token, Token_Data, verify_permission
from app.utils import errors as general_errors
from app.utils.supabase import user_info_db, user_roles_db

from app.endpoints.activity.services import get_user_started_course_view_logs_by_uid


from .schemas import User_info_data, User_info_and_groups_data
from .services import (
    get_all_users_info_with_offset_and_limit,
    get_user_details_by_uid,
)

router = APIRouter()
user_management_logger = logger.getChild("user management")


@router.get("/all", tags=["management", "admin"])
def get_all_user(
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves a paginated list of all users.

    Functionality:
    - Fetches all user records from the database.
    - Supports pagination.

    Parameters:
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`USER_MANAGEMENT`).

    Returns:
    - A paginated response object containing a list of user data and a total count.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if the database query fails.
    """
    # Check if the user has permission
    if not verify_permission(token_payload.uid, 0, "USER_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    response = get_all_users_info_with_offset_and_limit(page, items_per_page)

    return response


@router.get("/{user_id}", tags=["management", "admin"])
def get_user_info(
    user_id: str, token_payload: User_Data = Depends(verify_token)
) -> User_info_and_groups_data:
    """
    Retrieves detailed information for a specific user, including their groups and roles.

    Functionality:
    - Fetches the user's profile information.
    - Retrieves the list of groups the user is a member of, along with their roles in each group.
    - Lists any private courses the user has access to.

    Parameters:
    - user_id: The UID of the user to retrieve information for.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`USER_MANAGEMENT`).

    Returns:
    - A `User_info_and_groups_data` object containing the user's details.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if any of the database queries fail.
    """
    # Check if the user has permission
    if not verify_permission(token_payload.uid, 0, "USER_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    respone = get_user_details_by_uid(user_id)

    return respone


@router.get("/{user_id}/activity/history", tags=["management", "admin"])
def get_user_view_logs_by_user_id(
    user_id: str,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves the viewing history for a specific user.

    Functionality:
    - Fetches a paginated list of courses that the specified user has started.

    Parameters:
    - user_id: The UID of the user whose activity is being requested.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`USER_MANAGEMENT`).

    Returns:
    - A paginated list of course view logs for the user.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if the database query fails.
    """
    # Check if the user has permission
    if not verify_permission(token_payload.uid, 0, "USER_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    response = get_user_started_course_view_logs_by_uid(
        uid=user_id, page=page, items_per_page=items_per_page
    )

    return response


@router.get("/search/{search_payload}", tags=["management", "admin"])
def search_user(
    search_payload: str,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Searches for users by name or email.

    Functionality:
    - Performs a case-insensitive search for users matching the search term in their name or email.
    - Returns a paginated list of matching users.

    Parameters:
    - search_payload: The string to search for.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`USER_MANAGEMENT`).

    Returns:
    - A paginated response object containing a list of matching user data and a total count.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if the database query fails.
    """
    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "USER_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    _offset = (page - 1) * items_per_page

    try:
        users = (
            user_info_db.select("*", count="exact")
            .or_(f"name.ilike.%{search_payload}%,email.ilike.%{search_payload}%")
            .order("name")
            .offset(_offset)
            .limit(items_per_page)
            .execute()
        )

    except Exception as e:
        user_management_logger.error(e)
        raise general_errors.DatabaseError

    return users


@router.post("/todo/{user_id}/update", tags=["management", "admin"])
def update_user_info(user_id: str, token_payload: User_Data = Depends(verify_token)):
    """
    Updates a user's information. (Placeholder)

    Functionality:
    - This is a placeholder endpoint for future implementation.

    Parameters:
    - user_id: The UID of the user to update.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`USER_MANAGEMENT`).

    Returns:
    - `False` as a placeholder.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "USER_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    return False


# @router.get("/todo/{user_id}/groups", tags=["management", "admin"])
# def get_user_roles(user_id: str, token_payload: User_Data = Depends(verify_token)):

#     """

#     Get the groups of the user.

#     Note:

#     JWT Required, No permission required.

#     Returns:

#         dict: Group data.

#     Raises:

#         GroupQueryError: If an error occurs while fetching the user's groups.

#     """

#         # Check if the user has permission to update landing page
#     if not verify_permission(token_payload.uid, 0, "USER_MANAGEMENT"):
#         raise general_errors.PermissionDeniedError


#     try:
#         # 查詢用戶的群組和角色
#         query_response = (
#             user_roles_db.select(
#                 "groups(id, name, description, owner, enable, banner_uri, icon_uri, tags, view_scope), roles(id,name)"
#             )
#             .eq("uid", user_id)
#             .execute()
#         )
#     except Exception as e:
#         user_management_logger.error(f"Error fetching user groups: {e}")
#         raise general_errors.GroupQueryError

#     # 獲取查詢結果
#     groups_data = query_response.data

#     # 構建結果字典，移除重複的群組
#     response = {}
#     for group in groups_data:

#         group_info = group.get("groups", {})
#         group_id = group_info.get("id")
#         group_name = group_info.get("name")
#         group_description = group_info.get("description")
#         group_owner = group_info.get("owner")
#         group_enable = group_info.get("enable")
#         group_banner_uri = group_info.get("banner_uri")
#         group_icon_uri = group_info.get("icon_uri")
#         group_tags = group_info.get("tags")
#         group_view_scope = group_info.get("view_scope")

#         if group_id not in response:
#             response[group_id] = {
#                 "id": group_id,
#                 "name": group_name,
#                 "description": group_description,
#                 "owner": group_owner,
#                 "enable": group_enable,
#                 "banner_uri": group_banner_uri,
#                 "icon_uri": group_icon_uri,
#                 "tags": group_tags,
#                 "view_scope": group_view_scope,
#                 "roles": [],
#             }

#         # 添加角色到對應的群組
#         role_info = group.get("roles", {})
#         response[group_id]["roles"].append(
#             {"id": role_info.get("id"), "name": role_info.get("name")}
#         )

#     # remove group_id == 0

#     # 轉換為所需的格式
#     formatted_response = [
#         {
#             "id": group_id,
#             "name": data["name"],
#             "description": data["description"],
#             "owner": data["owner"],
#             "enable": data["enable"],
#             "banner_uri": data["banner_uri"],
#             "icon_uri": data["icon_uri"],
#             "tags": data["tags"],
#             "view_scope": data["view_scope"],
#             "roles": data["roles"],
#         }
#         for group_id, data in response.items()
#     ]

#     # remove group_id == 0
#     formatted_response = [group for group in formatted_response if group["id"] != 0]

#     response = {"groups": formatted_response, "count": len(formatted_response)}

#     return response
