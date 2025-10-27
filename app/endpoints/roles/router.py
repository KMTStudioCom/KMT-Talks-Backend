import jwt
from fastapi import APIRouter, Depends
from typing import Optional, Union, List

from app.utils.access.schemas import User_Data

from .schemas import (
    Role_creation_data,
    Role_grant_data,
    Role_info_data,
    Role_query_response_data,
    Role_revoke_data,
)
from .services import get_role_info_by_id
from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission
from app.utils.access import Token_Data
from app.utils import errors as general_errors
from app.utils.supabase import role_permission_db, user_roles_db, roles_db
from app.utils.permission import (
    role_name_to_id,
    check_role_id_exist,
    check_group_id_exist,
)


router = APIRouter()
role_logger = logger.getChild("roles")

"""
get all roles info - done
get all permissions for roles - done
get all permission
add permission to role
remove permission from role
update permission for role
頻道成員 / 管理員 / 超級管理員新增 - done
頻道成員 / 管理員 / 超級管理員刪除 - done
頻道成員 / 超級管理員名單 - done
"""


@router.get("/all", tags=["roles", "admin"])
async def get_all_roles(
    token_payload: Token_Data = Depends(verify_token),
) -> Role_query_response_data:
    """
    Retrieves a list of all roles and their associated permissions.

    Functionality:
    - Fetches all roles defined in the system.
    - For each role, it lists all granted permissions.

    Parameters:
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`GET_ROLES`).

    Returns:
    - A `Role_query_response_data` object containing a list of roles and their permissions.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `RoleNotFoundError` if the initial database query fails.
    - Raises `ParseError` if processing the role and permission data fails.
    """

    if not verify_permission(token_payload.uid, 0, "GET_ROLES"):
        raise general_errors.PermissionDeniedError

    all_roles = roles_db.select("id, name").execute().data

    try:
        raw_data = (
            role_permission_db.select("roles(id, name), permissions(*)").execute().data
        )
    except Exception as e:
        role_logger.error(e)
        raise general_errors.RoleNotFoundError

    try:
        if not raw_data:
            return []

        role_map = {}
        for item in raw_data:
            role = item.get("roles", {})
            perm = item.get("permissions", {})
            role_id = role.get("id")
            role_name = role.get("name")

            if role_id not in role_map:
                role_map[role_id] = {
                    "role_id": role_id,
                    "name": role_name,
                    "permissions": [],
                }

            role_map[role_id]["permissions"].append(
                {
                    "permission_id": perm.get("id"),
                    "scope": perm.get("scope"),
                    "action": perm.get("action"),
                    "edited_at": perm.get("edited_at"),
                    "description": perm.get("description"),
                }
            )

        for role in all_roles:
            rid = role["id"]
            rname = role["name"]
            if rid not in role_map:
                role_map[rid] = {
                    "role_id": rid,
                    "name": rname,
                    "permissions": [],
                }

        response_data = list(role_map.values())

        respone = {"data": response_data}

        return respone

    except Exception as e:
        role_logger.error(e)
        raise general_errors.ParseError


@router.get("/{role_payload}/info", tags=["roles", "admin"])
async def get_role_info(
    role_payload: Union[int, str], token_payload: User_Data = Depends(verify_token)
) -> Role_info_data:
    """
    Retrieves detailed information for a single role by its ID or name.

    Functionality:
    - Fetches a role's details, including its full list of permissions.
    - Can look up the role using either its unique ID or its name.

    Parameters:
    - role_payload: The ID (integer) or name (string) of the role.
    - token_payload: The authenticated user's data.

    Usage:
    Requires a valid user authentication token.

    Returns:
    - A `Role_info_data` object with the role's details and permissions.

    Error handling:
    - Raises `RoleNotFoundError` if the role does not exist.
    - Raises `DatabaseError` if the database query fails.
    """

    try:
        target_role_id = int(role_payload)

        if check_role_id_exist(target_role_id) == False:
            raise general_errors.RoleNotFoundError

    except ValueError:

        target_role_id = role_name_to_id(role_payload)

    except Exception as e:
        role_logger.error(e)
        raise general_errors.RoleNotFoundError

    response = get_role_info_by_id(target_role_id)

    return response


@router.post("/todo/create", tags=["roles", "admin"])
async def create_role(
    role_creation_payload: Role_creation_data,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Creates a new role. (Placeholder)

    Functionality:
    - This is a placeholder endpoint for future implementation.

    Parameters:
    - role_creation_payload: Data for the new role.
    - token_payload: The authenticated user's data.

    Returns:
    - `False` as a placeholder.
    """
    return False


@router.post("/grant", tags=["roles", "admin"])
async def grant_permission(
    data: Role_grant_data,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Grants a role to a user within a specific group.

    Functionality:
    - Assigns a role to a user for a given group.
    - Checks if the user already has the role in that group to prevent duplicates.

    Parameters:
    - data: A `Role_grant_data` object containing `target_uid`, `target_group_id`, and `role_payload` (ID or name).
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges for the group (`GRANT_ROLE`).

    Returns:
    - A dictionary confirming the grant, including the user's updated list of roles in the group.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `RoleNotFoundError` if the specified role does not exist.
    - Raises `GroupNotFoundError` if the specified group does not exist.
    - Raises `RoleAlreadyGrantedError` if the user already has the role in the group.
    - Raises `DatabaseError` if database operations fail.
    """

    # Check if the user has permission to create a group
    if (
        verify_permission(token_payload.uid, data.target_group_id, "GRANT_ROLE")
        == False
    ):
        raise general_errors.PermissionDeniedError

    try:
        target_role_id = int(data.role_payload)

        if check_role_id_exist(target_role_id) == False:
            raise general_errors.RoleNotFoundError

    except ValueError:

        target_role_id = role_name_to_id(data.role_payload)

    except Exception as e:
        role_logger.error(e)
        raise general_errors.RoleNotFoundError

    if check_group_id_exist(data.target_group_id) == False:
        raise general_errors.GroupNotFoundError

    previous_user_roles_in_target_group = (
        user_roles_db.select("roles(id)")
        .eq("uid", data.target_uid)
        .eq("group_id", data.target_group_id)
        .execute()
    )
    previous_user_roles_id = []

    for role in previous_user_roles_in_target_group.data:
        _role_id = role.get("roles", {}).get("id")
        previous_user_roles_id.append(_role_id)

    if target_role_id in previous_user_roles_id:
        raise general_errors.RoleAlreadyGrantedError

    try:
        user_roles_db.insert(
            {
                "uid": data.target_uid,
                "group_id": data.target_group_id,
                "role_id": target_role_id,
            }
        ).execute()

    except Exception as e:
        role_logger.error(e)
        raise general_errors.DatabaseError

    try:
        user_roles_in_target_group = (
            user_roles_db.select("groups(name), roles(id,name)")
            .eq("uid", data.target_uid)
            .eq("group_id", data.target_group_id)
            .execute()
        )
    except Exception as e:
        role_logger.error(e)
        raise general_errors.DatabaseError

    roles = []
    for role in user_roles_in_target_group.data:
        role_info = role.get("roles", {})
        role_id = role_info.get("id")
        role_name = role_info.get("name")
        roles.append({"id": role_id, "name": role_name})

    response = {
        "status": "success",
        "user_id": data.target_uid,
        "group_id": data.target_group_id,
        "roles": roles,
    }

    return response


@router.post("/revoke", tags=["roles", "admin"])
def revoke_permission(
    data: Role_revoke_data,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Revokes a role from a user within a specific group.

    Functionality:
    - Removes a role assignment from a user for a given group.
    - Prevents users from revoking their own roles.

    Parameters:
    - data: A `Role_revoke_data` object containing `target_uid`, `target_group_id`, and `role_payload` (ID or name).
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges for the group (`ROLE_MANAGEMENT`).

    Returns:
    - A dictionary confirming the revocation, including the user's updated list of roles in the group.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `RoleNotFoundError` if the specified role does not exist.
    - Raises `GroupNotFoundError` if the specified group does not exist.
    - Raises `RoleNotGrantedError` if the user does not have the role to be revoked.
    - Raises `SelfRevokeError` if a user attempts to revoke their own role.
    - Raises `DatabaseError` if database operations fail.
    """

    # Check if the user has permission to create a group
    if (
        verify_permission(token_payload.uid, data.target_group_id, "ROLE_MANAGEMENT")
        == False
    ):
        raise general_errors.PermissionDeniedError

    try:
        target_role_id = int(data.role_payload)

        if check_role_id_exist(target_role_id) == False:
            raise general_errors.RoleNotFoundError

    except ValueError:

        target_role_id = role_name_to_id(data.role_payload)

    except Exception as e:
        role_logger.error(e)
        raise general_errors.RoleNotFoundError

    if check_group_id_exist(data.target_group_id) == False:
        raise general_errors.GroupNotFoundError

    previous_user_roles_in_target_group = (
        user_roles_db.select("roles(id)")
        .eq("uid", data.target_uid)
        .eq("group_id", data.target_group_id)
        .execute()
    )
    previous_user_roles_id = []

    for role in previous_user_roles_in_target_group.data:
        _role_id = role.get("roles", {}).get("id")
        previous_user_roles_id.append(_role_id)

    if target_role_id not in previous_user_roles_id:
        raise general_errors.RoleNotGrantedError

    if data.target_uid == token_payload.uid:
        raise general_errors.SelfRevokeError

    try:
        revoke_response = (
            user_roles_db.delete()
            .eq("uid", data.target_uid)
            .eq("group_id", data.target_group_id)
            .eq("role_id", target_role_id)
            .execute()
        )

    except Exception as e:
        role_logger.error(e)
        raise general_errors.DatabaseError

    try:
        user_roles_in_target_group = (
            user_roles_db.select("groups(name), roles(id,name)")
            .eq("uid", data.target_uid)
            .eq("group_id", data.target_group_id)
            .execute()
        )
    except Exception as e:

        role_logger.error(e)
        raise general_errors.DatabaseError

    roles = []

    for role in user_roles_in_target_group.data:

        role_info = role.get("roles", {})
        role_id = role_info.get("id")
        role_name = role_info.get("name")
        roles.append({"id": role_id, "name": role_name})

    response = {
        "status": "success",
        "user_id": data.target_uid,
        "group_id": data.target_group_id,
        "roles": roles,
    }

    return response
