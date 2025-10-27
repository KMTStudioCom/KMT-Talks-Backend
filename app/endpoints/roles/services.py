from app.utils.logger import logger
from app.utils.supabase import role_permission_db, user_roles_db
from .schemas import Role_info_data
from app.utils import errors as general_errors

role_logger = logger.getChild("roles")


def get_role_info_by_id(role_id: int) -> Role_info_data:

    try:
        role_info = (
            role_permission_db.select("roles(id, name), permissions(*)")
            .eq("role_id", role_id)
            .execute()
        ).data
    except Exception as e:
        role_logger.error(e)
        raise general_errors.GroupCreateError

    role_name = role_info[0].get("roles", {}).get("name")

    role_info_data = {
        "name": role_name,
        "role_id": role_info[0].get("roles", {}).get("id"),
        "permissions": [],
    }

    for item in role_info:
        permission = item.get("permissions", {})
        permission_info = {
            "permission_id": permission.get("id"),
            "action": permission.get("action"),
            "description": permission.get("description"),
        }
        role_info_data["permissions"].append(permission_info)

    return role_info_data


def get_all_roles_info_with_offset_and_limit(page: int, items_per_page: int):

    _offset = (page - 1) * items_per_page

    roles = (
        role_permission_db.select("*", count="exact")
        .order("id")
        .offset(_offset)
        .limit(items_per_page)
        .execute()
    )

    return roles
