from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
import time

from .schemas import User_Data
from app.utils import errors as general_errors

from app.utils.logger import logger
from app.utils.permission import (
    get_global_roles,
    get_roles_in_group,
    get_role_permissions,
    get_action_scope,
)
from app.utils.config import config
from app.utils.supabase import user_info_db
from app.utils.redis import add_blacklist_token, is_token_blacklisted

access_logger = logger.getChild("access")


def verify_token(
    token: HTTPAuthorizationCredentials = Depends(HTTPBearer()),
) -> User_Data:

    try:
        payload = jwt.decode(token.credentials, config.JWT_SECRET, algorithms=["HS256"])

    except Exception as e:
        access_logger.error(f"Failed to decode token: {e}")
        raise general_errors.InvalidToken

    if payload.get("exp") < int(time.time()):
        raise general_errors.InvalidToken

    if is_token_blacklisted(token.credentials):
        raise general_errors.InvalidToken

    uid = payload.get("uid")
    email = payload.get("email")
    full_name = payload.get("full_name")
    avatar_uri = payload.get("avatar_uri")

    response = User_Data(
        uid=uid, email=email, full_name=full_name, avatar_uri=avatar_uri
    )

    return response


def optional_verify_token(
    token: HTTPAuthorizationCredentials = Depends(HTTPBearer(auto_error=False)),
) -> User_Data:

    if token is None:
        return None

    response = verify_token(token)

    return response


def verify_user(uid: str):
    """
    Verifies if a user exists.

    Args:
        uid (str): User ID.

    Returns:
        bool: True if the user exists, False otherwise.
    """
    # Check if the user exists
    try:
        user = user_info_db.select("id").eq("id", uid).execute()
    except Exception as e:
        access_logger.error(f"Failed to verify user {uid}: {e}")
        raise general_errors.DatabaseError

    if not user.data:
        return False

    return True


def verify_permission(uid: str, group_id: int, action: str) -> bool:
    """
    Verifies if a user has permission to perform a specific action in a group.

    Args:
        uid (str): User ID.
        group_id (int): Group ID.
        action (str): Action to be performed.

    Returns:
        bool: True if the user has permission, False otherwise.
    """
    # Check if the user is a global admin
    if "GLOBAL_ADMIN" in get_global_roles(uid):
        return True

    # Get the action scope
    action_scope = get_action_scope(action)

    if action_scope == "private":
        return False

    # Get the roles of the user in the group
    group_roles = get_roles_in_group(uid, group_id)

    access_logger.debug(f"user {uid} roles in group {group_id}: {group_roles}")

    # Check if any role is a group admin
    for role in group_roles:
        if role.get("name") == "GROUP_ADMIN":
            return True

    # Check if the action scope matches the role scope
    for role in group_roles:
        if role.get("permission_scope") == action_scope:
            # Check if any role has the required permission
            role_id = role.get("id")
            if action in get_role_permissions(role_id):
                return True

    if action_scope == "public" or action_scope == "user":
        return True

    return False


def verify_token_and_permission(
    group_id: int,
    action: str,
    token: HTTPAuthorizationCredentials = Depends(HTTPBearer()),
) -> User_Data:
    """
    Verifies if a user has permission to perform a specific action in a group.

    Args:
        uid (str): User ID.
        group_id (int): Group ID.
        action (str): Action to be performed.
        token (HTTPAuthorizationCredentials, optional): Token. Defaults to Depends(HTTPBearer()).

    Returns:
        Token_Data: User data.
    """
    token_payload = verify_token(token)

    if not verify_permission(token_payload.uid, group_id, action):
        raise general_errors.PermissionDenied

    # print(token_payload)

    return token_payload
