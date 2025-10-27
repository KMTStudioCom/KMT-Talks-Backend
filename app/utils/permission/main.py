from app.utils.supabase import (
    user_roles_db,
    role_permission_db,
    roles_db,
    groups_db,
    permissions_db,
)
from app.utils import errors as general_errors
from app.utils.logger import logger


def get_global_roles(uid: str) -> list:
    group_id = 0
    try:
        # 先從 user_roles 中取得角色
        user_roles = (
            user_roles_db.select("roles(name)")
            .eq("uid", uid)
            .eq("group_id", group_id)
            .execute()
        )
    except Exception as e:
        logger.error(e)
        raise DatabaseError

    response = []
    for role in user_roles.data:
        role_name = role.get("roles", {}).get("name")
        response.append(role_name)

    return response


def get_roles_in_group(uid: str, group_id: str) -> list:
    # 先從 user_roles 中取得角色
    user_roles = (
        user_roles_db.select("id,roles(name, permission_scope)")
        .eq("uid", uid)
        .eq("group_id", group_id)
        .execute()
    )
    response = []

    for role in user_roles.data:
        role_id = role.get("id")
        role_name = role.get("roles", {}).get("name")
        permission_scope = role.get("roles", {}).get("permission_scope")
        _data = {"id": role_id, "name": role_name, "permission_scope": permission_scope}
        response.append(_data)
    return response


def role_name_to_id(role_name: str) -> int:
    try:
        role = roles_db.select("id").eq("name", role_name).execute()

    except Exception as e:
        logger.error(e)
        raise DatabaseError

    if role.data == None or len(role.data) == 0:
        raise RoleNotFoundError

    # print(role.data)

    role_id = role.data[0].get("id")

    # print(f"role_id: {role_id}")

    return role_id


def check_role_id_exist(role_id: int) -> bool:
    try:
        role = roles_db.select("id").eq("id", role_id).execute()
        if len(role.data) == 0:
            return False
    except Exception as e:
        logger.error(e)
        raise DatabaseError

    return True


def check_group_id_exist(group_id: int) -> bool:
    try:
        group = groups_db.select("id").eq("id", group_id).execute()

        if len(group.data) == 0:
            return False
    except Exception as e:
        logger.error(e)
        raise DatabaseError
    return True


def get_role_permissions(role_payload: int | str) -> list:

    role_id = role_payload

    if type(role_payload) is not int:
        role_id = role_name_to_id(role_payload)

    role_permissions = (
        role_permission_db.select("permission_id(action)")
        .eq("role_id", role_id)
        .execute()
    )
    response = []

    for role_permission in role_permissions.data:
        permission_id = role_permission.get("permission_id")
        action = permission_id.get("action")
        response.append(action)

    return response


def get_group_owner(group_id: int) -> str:
    try:
        owner = groups_db.select("owner").eq("id", group_id).execute()
        owner_id = owner.data[0].get("owner")
    except Exception as e:
        logger.error(e)
        raise DatabaseError
    return owner_id


def get_action_scope(action: str) -> str:
    try:
        action_scope = (
            permissions_db.select("scope").eq("action", action).execute().data
        )

        if len(action_scope) == 0:
            return "private"

        action_scope = action_scope[0].get("scope")

    except Exception as e:
        logger.error(e)
        raise DatabaseError

    return action_scope
