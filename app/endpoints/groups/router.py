import jwt
from fastapi import APIRouter, Depends, UploadFile
from typing import List, Union, Optional

from pydantic import PositiveInt

from .schemas import (
    Group_Creation_Data,
    Group_query_data,
    Image_data,
    Image_query_data,
    Members_query_response_data,
    Group_data,
)
from .services import (
    get_all_groups_with_offset_and_limit,
    get_group_courses_with_offset_and_limit,
    get_group_courses_count,
    get_all_images_in_group_with_offset_and_limit,
    update_group_tags,
    get_group_tags_by_group_id,
)

from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission, optional_verify_token
from app.utils.access import User_Data
from app.utils.permission import get_roles_in_group
from app.utils.supabase import groups_db, user_roles_db, group_images_db
from app.utils.cloudflare import r2
from app.utils import errors as general_errors
from app.utils.permission import (
    role_name_to_id,
    check_role_id_exist,
    check_group_id_exist,
)

from app.endpoints.management.services import get_user_details_by_uid
from app.endpoints.courses.schemas import Course_query_response_data

router = APIRouter()

group_logger = logger.getChild("groups")


@router.post("/create", tags=["groups", "admin"])
async def create(
    group_creation_payload: Group_Creation_Data,
    token_payload: User_Data = Depends(verify_token),
) -> Group_data:
    """
    Creates a new group.

    Functionality:
    - Allows an admin to create a new group with specified details.
    - The user creating the group is automatically assigned as the group's owner and admin.
    - Associates tags with the group if provided.

    Parameters:
    - group_creation_payload: A `Group_Creation_Data` object with details for the new group.
    - token_payload: The authenticated user's data, used for permission checking and ownership assignment.

    Usage:
    Requires global admin privileges (`CREATE_GROUP`).

    Returns:
    - A `Group_data` object representing the newly created group, including its tags.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks the required permissions.
    - Raises `GroupCreateError` if the group creation fails in the database.
    - Raises `DatabaseError` if fetching the final group data fails.
    """

    # Check if the user has permission to create a group
    # user should have global admin permission in order to create a group
    if verify_permission(token_payload.uid, 0, "CREATE_GROUP") == False:
        raise general_errors.PermissionDeniedError

    # Create a group
    try:
        group = groups_db.insert(
            {
                "name": group_creation_payload.name,
                "description": group_creation_payload.description,
                "owner": token_payload.uid,
                "banner_uri": group_creation_payload.banner_uri,
                "icon_uri": group_creation_payload.icon_uri,
                "view_scope": group_creation_payload.view_scope.value,
            }
        ).execute()
    except Exception as e:
        group_logger.error(e)
        raise general_errors.GroupCreateError

    try:
        # Add the user to the group as an admin
        user_roles_db.insert(
            {
                "uid": token_payload.uid,
                "group_id": group.data[0].get("id"),
                "role_id": 4,
            }
        ).execute()

    except Exception as e:
        group_logger.error(e)
        raise general_errors.GroupCreateError

    group_id = group.data[0].get("id")

    if group_creation_payload.tags != None:
        update_group_tags(group_id, group_creation_payload.tags)

    try:
        response = groups_db.select("*").eq("id", group_id).execute().data[0]

        # get group tags
        _tags = get_group_tags_by_group_id(group_id)
        response["tags"] = _tags

    except Exception as e:
        group_logger.error(f"Failed to get group data for group {group_id}: {str(e)}")
        raise general_errors.DatabaseError

    return response


@router.get("/me", tags=["groups", "user"])
async def get_my_groups(
    group_global: bool = False, token_payload: User_Data = Depends(verify_token)
):
    """
    Retrieves all groups the authenticated user is a member of.

    Functionality:
    - Fetches a list of groups associated with the user's token.
    - For each group, it includes the user's roles within that group.
    - Can optionally include global groups (group_id = 0).

    Parameters:
    - group_global: If `True`, includes global groups in the response (default: `False`).
    - token_payload: The authenticated user's data.

    Usage:
    Requires a valid user authentication token. Used to display a user's group memberships.

    Returns:
    - A dictionary containing a list of group data and the total count.

    Error handling:
    - Raises `GroupQueryError` if fetching the group data fails.
    """
    try:
        # 一次性查詢用戶的群組、角色和群組信息
        query = user_roles_db.select(
            "groups(id, name, description, owner, enable, banner_uri, icon_uri, view_scope), roles(id, name)"
        ).eq("uid", token_payload.uid)

        # 如果不需要全域群組，直接在查詢階段過濾掉
        if not group_global:
            query = query.neq("group_id", 0)

        query_response = query.execute()
        groups_data = query_response.data

        # 使用字典處理群組數據以避免重複
        groups_dict = {}
        for group in groups_data:
            group_info = group.get("groups", {})
            group_id = group_info.get("id")

            if group_id not in groups_dict:
                # 只有第一次遇到該群組時獲取群組標籤
                group_tags = get_group_tags_by_group_id(group_id)
                groups_dict[group_id] = {**group_info, "tags": group_tags, "roles": []}

            # 添加角色到對應的群組
            role_info = group.get("roles", {})
            groups_dict[group_id]["roles"].append(
                {"id": role_info.get("id"), "name": role_info.get("name")}
            )

        # 直接轉換為列表
        formatted_response = list(groups_dict.values())

        response = {"groups": formatted_response, "count": len(formatted_response)}

        return response

    except Exception as e:
        group_logger.error(f"Error fetching user groups: {e}")
        raise general_errors.GroupQueryError


@router.get("/id/{group_id}", tags=["groups", "user"])
async def get_group_by_id(
    group_id: int,
    enable: Optional[bool] = None,
    token_payload: User_Data = Depends(optional_verify_token),
):
    """
    Retrieves detailed information for a single group by its ID.

    Functionality:
    - Fetches a group's details using its unique ID.
    - Includes the count of courses within the group and its associated tags.
    - By default, only counts enabled courses (enable=true)
    - Only counts disabled courses (enable=false) when user has admin permissions

    Parameters:
    - group_id: The unique ID of the group to retrieve.
    - enable: Optional filter for course enable status. Defaults to true.
             Only admin users can query enable=false courses.
    - token_payload: Optional user token data for authentication (required for disabled courses)

    Usage:
    This endpoint is public for enabled courses.
    Admin authentication required for disabled courses.

    Returns:
    - A dictionary containing the group's data, or an empty dictionary if not found.

    Error handling:
    - Raises PermissionDeniedError if non-admin tries to access disabled courses
    - Raises `DatabaseError` if the database query fails.
    """

    try:
        response = groups_db.select("*").eq("id", group_id).execute().data

    except Exception as e:
        group_logger.error(f"Failed to get group data for group {group_id}: {str(e)}")
        raise general_errors.DatabaseError

    if len(response) == 0:
        raise general_errors.GroupNotFoundError

    response = response[0]

    # Determine if we should count non-enabled courses
    non_enabled_course = False

    if enable is False:
        # User explicitly requested disabled courses
        if token_payload is None:
            raise general_errors.PermissionDeniedError
        # Check if the user has admin or higher permission
        if not verify_permission(token_payload.uid, 0, "VIEW_NON_ENABLED_COURSES"):
            raise general_errors.PermissionDeniedError
        non_enabled_course = True

    courses_count = get_group_courses_count(
        group_id=group_id, non_enabled_course=non_enabled_course
    )
    response["courses_count"] = courses_count
    # get group tags
    _tags = get_group_tags_by_group_id(group_id)
    response["tags"] = _tags

    return response


# @router.get("/{group_payload}/info", tags=["groups", "user"])
# async def get_group_info(group_payload: Union[int, str]):
#     """

#     Get a group by ID or name.

#     Args:

#         group_payload (Union[int, str]): Group ID or name.

#     Returns:

#         dict: Group data.

#     Raises:

#         GroupQueryError: If an error occurs while fetching the group.

#     """

#     try:
#         group_id = int(group_payload)
#         response = groups_db.select("*").eq("id", group_id).execute().data[0]
#     except ValueError:
#         try:
#             group_name = group_payload
#             response = groups_db.select("*").eq("name", group_name).execute().data[0]

#         except Exception as e:
#             group_logger.error(e)
#             raise DatabaseError

#     group_id = response.get("id")

#     try:
#         # get group tags
#         _tags = get_group_tags_by_group_id(group_id)
#         response["tags"] = _tags

#     except Exception as e:
#         group_logger.error(
#             f"Failed to get group data for group {group_id}: {str(e)}"
#         )
#         raise DatabaseError

#     return response


@router.get("/name/{group_name}", tags=["groups", "user"])
async def get_group_by_name(
    group_name: str,
    enable: Optional[bool] = None,
    token_payload: User_Data = Depends(optional_verify_token),
):
    """
    Retrieves detailed information for a single group by its name.

    Functionality:
    - Fetches a group's details using its unique name.
    - Includes the count of courses and associated tags for each matching group.
    - By default, only counts enabled courses (enable=true)
    - Only counts disabled courses (enable=false) when user has admin permissions

    Parameters:
    - group_name: The name of the group to retrieve.
    - enable: Optional filter for course enable status. Defaults to true.
             Only admin users can query enable=false courses.
    - token_payload: Optional user token data for authentication (required for disabled courses)

    Usage:
    This endpoint is public for enabled courses.
    Admin authentication required for disabled courses.

    Returns:
    - A response object containing a list of matching groups and a total count.

    Error handling:
    - Raises PermissionDeniedError if non-admin tries to access disabled courses
    - Raises `DatabaseError` if the database query fails.
    """

    try:
        response = groups_db.select("*", count="exact").eq("name", group_name).execute()

        if response.count == 0:
            response_data = []
            return {"data": response_data, "count": 0}

        response_data = response.data

        # Determine if we should count non-enabled courses
        non_enabled_course = False

        if enable is False:
            # User explicitly requested disabled courses
            if token_payload is None:
                raise general_errors.PermissionDeniedError
            # Check if the user has admin or higher permission
            if not verify_permission(token_payload.uid, 0, "VIEW_NON_ENABLED_COURSES"):
                raise general_errors.PermissionDeniedError
            non_enabled_course = True

        for group in response_data:
            group_id = group.get("id")
            courses_count = get_group_courses_count(
                group_id=group_id, non_enabled_course=non_enabled_course
            )
            group["courses_count"] = courses_count
            # get group tags
            _tags = get_group_tags_by_group_id(group_id)
            group["tags"] = _tags

    except Exception as e:
        group_logger.error(f"Failed to get group data for group {group_name}: {str(e)}")
        raise general_errors.DatabaseError

    return response


@router.post("/update/{group_id}", tags=["groups", "admin"])
async def update_group(
    group_id: int,
    group_update_payload: Group_Creation_Data,
    token_payload: User_Data = Depends(verify_token),
) -> Group_data:
    """
    Updates an existing group's information.

    Functionality:
    - Modifies a group's details, such as name, description, and tags.
    - Verifies that the user has the necessary permissions to update the group.

    Parameters:
    - group_id: The ID of the group to update.
    - group_update_payload: A `Group_Creation_Data` object with the fields to be updated.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires group admin privileges (`UPDATE_GROUP`).

    Returns:
    - A `Group_data` object with the updated group information.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `GroupQueryError` if fetching user's groups fails.
    - Raises `EmptyPayloadError` if the update payload is empty.
    - Raises `DatabaseError` if the database update or subsequent fetch fails.
    """

    # Check if the user has permission to update a group
    if not verify_permission(token_payload.uid, group_id, "UPDATE_GROUP"):
        raise general_errors.PermissionDeniedError

    try:
        # 查詢用戶的群組和角色
        query_response = (
            user_roles_db.select("groups(id)").eq("uid", token_payload.uid).execute()
        )

        if not query_response.data or group_id not in [
            group.get("groups", {}).get("id") for group in query_response.data
        ]:
            raise general_errors.PermissionDeniedError

    except Exception as e:
        group_logger.error(f"Error fetching user groups: {e}")
        raise general_errors.GroupQueryError

    tags = []

    if group_update_payload.tags != None:
        for tag in group_update_payload.tags:
            tags.append(tag)

        group_update_payload.tags = None

    update_data = group_update_payload.model_dump()

    if update_data.get("view_scope") != None:
        update_data["view_scope"] = update_data["view_scope"].value

    for data in list(update_data.keys()):
        if update_data[data] == None:
            update_data.pop(data)

    if update_data == {} and tags == []:
        raise general_errors.EmptyPayloadError

    update_data["last_updated_at"] = "now()"

    try:
        groups_db.update(update_data).eq("id", group_id).execute()

    except Exception as e:
        group_logger.error("Failed to update group: " + str(e))
        raise general_errors.DatabaseError

    if tags != None:
        update_group_tags(group_id, tags)

    try:
        response = groups_db.select("*").eq("id", group_id).execute().data[0]

        # get group tags
        _tags = get_group_tags_by_group_id(group_id)
        response["tags"] = _tags

    except Exception as e:
        group_logger.error(f"Failed to get group data for group {group_id}: {str(e)}")
        raise general_errors.DatabaseError

    return response


@router.post("/{group_id}/image", tags=["groups", "admin"])
async def upload_group_image(
    group_id: int,
    image: UploadFile,
    title: str = None,
    description: str = None,
    token_payload: User_Data = Depends(verify_token),
) -> Image_data:
    """
    Uploads an image to a specific group.

    Functionality:
    - Allows users with appropriate permissions to upload an image file.
    - Stores the image in an R2 bucket.
    - Creates a corresponding record in the `group_images` table.

    Parameters:
    - group_id: The ID of the group to which the image will be uploaded.
    - image: The image file to upload.
    - title: An optional title for the image.
    - description: An optional description for the image.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires group-level permissions (`UPLOAD_IMAGE`).

    Returns:
    - An `Image_data` object with details of the uploaded image record.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if the database insertion fails.
    - R2 upload errors are handled within the `r2.upload_photo` service.
    """

    # Check if the user has permission to update a group
    if not verify_permission(token_payload.uid, group_id, "UPLOAD_IMAGE"):
        raise general_errors.PermissionDeniedError

    response = r2.upload_photo(image, group_id)

    try:
        image_db_response = group_images_db.insert(
            {
                "group_id": group_id,
                "image_id": response["id"],
                "image_uri": response["uri"],
                "upload_by": token_payload.uid,
                "title": title,
                "description": description,
            }
        ).execute()

    except Exception as e:
        group_logger.error(e)
        raise general_errors.DatabaseError

    return image_db_response.data[0]


@router.get("/{group_id}/image", tags=["groups", "user"])
async def get_group_images(
    group_id: int,
    page: int = 1,
    items_per_page: int = 10,
    token_payload: User_Data = Depends(verify_token),
) -> Image_query_data:
    """
    Retrieves a paginated list of all images within a group.

    Functionality:
    - Fetches all image records associated with a specific group.
    - Supports pagination.

    Parameters:
    - group_id: The ID of the group.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires group-level permissions (`GET_ALL_IMAGES`).

    Returns:
    - An `Image_query_data` object containing a list of image data and a total count.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if the database query fails.
    """

    if not verify_permission(token_payload.uid, group_id, "GET_ALL_IMAGES"):
        raise general_errors.PermissionDeniedError

    images = get_all_images_in_group_with_offset_and_limit(
        group_id=group_id, page=page, items_per_page=items_per_page
    )

    return images


@router.post("/{group_id}/image/{image_payload}/remove", tags=["groups", "admin"])
async def remove_group_image(
    group_id: int,
    image_payload: Union[int, str],
    token_payload: User_Data = Depends(verify_token),
) -> bool:
    """
    Removes an image from a group.

    Functionality:
    - Deletes an image from the R2 storage bucket.
    - Removes the corresponding image record from the database.
    - Can identify the image by its database ID or its unique image ID string.

    Parameters:
    - group_id: The ID of the group.
    - image_payload: The ID (integer) or image_id (string) of the image to remove.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires group-level permissions (`DELETE_IMAGE`).

    Returns:
    - `False` if the image was successfully removed (as it no longer exists), otherwise raises an error.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `GroupNotFoundError` if the group does not exist.
    - Raises `ImageNotExistsError` if the image does not exist in the group.
    - Raises `DatabaseError` if database operations fail.
    """

    if not verify_permission(token_payload.uid, group_id, "DELETE_IMAGE"):
        raise general_errors.PermissionDeniedError

    if check_group_id_exist(group_id) == False:
        raise general_errors.GroupNotFoundError

    try:
        image = group_images_db.select("*", count="exact")

        try:
            image_payload = int(image_payload)
        except ValueError:
            pass

        if isinstance(image_payload, int):
            image = image.eq("id", image_payload).eq("group_id", group_id).execute()

        elif isinstance(image_payload, str):
            image = (
                image.eq("image_id", image_payload).eq("group_id", group_id).execute()
            )

    except Exception as e:
        group_logger.error(e)
        raise general_errors.DatabaseError

    image_id = image.data[0].get("image_id")

    if image.count == 0:
        raise general_errors.ImageNotExistsError

    r2.delete_photo(image_id, group_id)

    try:
        response = group_images_db.delete().eq("image_id", image_id).execute()
    except Exception as e:
        group_logger.error(e)
        raise general_errors.DatabaseError

    # check if the image is removed

    try:
        response = group_images_db.select("*").eq("image_id", image_id).execute()
    except Exception as e:
        group_logger.error(e)
        raise general_errors.DatabaseError

    if response.count == 0:
        return False

    return True


@router.get("/{group_id}/course", tags=["groups", "user"])
async def get_group_courses(
    group_id: int,
    page: int = 1,
    items_per_page: int = 10,
    enable: Optional[bool] = None,
    token_payload: User_Data = Depends(optional_verify_token),
) -> Course_query_response_data:
    """
    Retrieves a paginated list of all courses within a group.

    Functionality:
    - Fetches all courses that belong to the specified group.
    - Supports pagination.
    - By default, only shows enabled courses (enable=true)
    - Only shows disabled courses (enable=false) when user has admin permissions

    Parameters:
    - group_id: The ID of the group.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - enable: Optional filter for course enable status. Defaults to true.
             Only admin users can query enable=false courses.

    Usage:
    This endpoint is public for enabled courses.
    Admin authentication required for disabled courses.

    Returns:
    - A `Course_query_response_data` object containing a list of course data and a total count.

    Error handling:
    - Raises `PermissionDeniedError` if non-admin tries to access disabled courses
    - Raises `DatabaseError` if the database query fails.
    """

    # Determine if we should show non-enabled courses
    non_enabled_course = False

    if enable is False:
        # User explicitly requested disabled courses
        if token_payload is None:
            raise general_errors.PermissionDeniedError
        # Check if the user has admin or higher permission
        if not verify_permission(token_payload.uid, 0, "VIEW_NON_ENABLED_COURSES"):
            raise general_errors.PermissionDeniedError
        non_enabled_course = True

    _offset = (page - 1) * items_per_page

    return get_group_courses_with_offset_and_limit(
        group_id=group_id,
        page=page,
        items_per_page=items_per_page,
        non_enabled_course=non_enabled_course,
    )


@router.get("/{group_id}/members", tags=["groups", "user"])
async def get_group_members(
    group_id: int,
    role_payload: Optional[Union[int, str]] = None,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
) -> Members_query_response_data:
    """
    Retrieves a paginated list of members in a group, with an optional role filter.

    Functionality:
    - Fetches all members of a specified group.
    - Can filter members by a specific role (ID or name).
    - Includes the roles of each member within the group.

    Parameters:
    - group_id: The ID of the group.
    - role_payload: An optional role ID (integer) or role name (string) to filter members.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - token_payload: The authenticated user's data.

    Usage:
    Requires a valid user authentication token.

    Returns:
    - A `Members_query_response_data` object containing a list of member data and a total count.

    Error handling:
    - Raises `RoleNotFoundError` if the specified role does not exist.
    - Raises `DatabaseError` if the database query fails.
    """

    _offset = (page - 1) * items_per_page

    query = user_roles_db.select("user_info(*)", count="exact").eq("group_id", group_id)

    if role_payload is not None:
        try:
            target_role_id = int(role_payload)

            if check_role_id_exist(target_role_id) == False:
                raise general_errors.RoleNotFoundError

        except ValueError:

            role_id = role_name_to_id(role_payload)

        except Exception as e:
            group_logger.error(e)
            raise general_errors.RoleNotFoundError

        query = query.eq("role_id", role_id)

    try:
        members = query.limit(items_per_page).offset(_offset).execute()

    except Exception as e:
        group_logger.error(e)
        raise general_errors.DatabaseError

    # Remove duplicates by uid using dictionary comprehension
    seen_uids = {}
    for member in members.data:
        user_info = member.get("user_info", {})
        uid = user_info.get("uid")
        if uid not in seen_uids:
            seen_uids[uid] = member

    # Replace members.data with deduplicated list
    members.data = list(seen_uids.values())

    members_data = []

    for member in members.data:

        _temp = member.get("user_info", {})
        _roles = get_roles_in_group(_temp.get("uid"), group_id)
        for role in _roles:
            role.pop("permission_scope")
        _temp["roles"] = _roles
        _temp.pop("user_metadata")
        members_data.append(_temp)

    response = {"data": members_data, "count": members.count}

    return response


@router.post("/todo/{group_id}/remove", tags=["groups", "admin"])
async def remove_group_member(
    group_id: int, token_payload: User_Data = Depends(verify_token)
):
    """
    Removes a member from a group. (Placeholder)

    Functionality:
    - This is a placeholder endpoint for future implementation.

    Parameters:
    - group_id: The ID of the group.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires group admin privileges (`DELETE_GROUP`).

    Returns:
    - `False` as a placeholder.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `GroupNotFoundError` if the group does not exist.
    """

    if not verify_permission(token_payload.uid, group_id, "DELETE_GROUP"):
        raise general_errors.PermissionDeniedError

    if check_group_id_exist(group_id) == False:
        raise general_errors.GroupNotFoundError

    return False


@router.get("/all", tags=["groups", "user"])
async def get_all_groups(
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
) -> Group_query_data:
    """
    Retrieves a paginated list of all groups in the system.

    Functionality:
    - Fetches all groups with pagination.

    Parameters:
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - token_payload: The authenticated user's data.

    Usage:
    Requires a valid user authentication token.

    Returns:
    - A `Group_query_data` object containing a list of group data and a total count.

    Error handling:
    - Raises `GroupQueryError` if fetching the groups fails.
    """

    _offset = (page - 1) * items_per_page

    response = get_all_groups_with_offset_and_limit(
        page=page, items_per_page=items_per_page
    )

    return response


@router.post("/{group_id}/member/add", tags=["groups", "admin"])
async def add_group_member(
    group_id: int, target_uid: str, token_payload: User_Data = Depends(verify_token)
):
    """
    Adds a user to a group with a default 'view' role.

    Functionality:
    - Assigns a user to a group.
    - Grants the user the default 'view' role within that group.
    - Checks if the user is already a member with that role.

    Parameters:
    - group_id: The ID of the group.
    - target_uid: The UID of the user to add.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires group admin privileges (`UPDATE_GROUP`).

    Returns:
    - The full details of the user who was added, including their updated roles in the group.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `GroupNotFoundError` if the group does not exist.
    - Raises `RoleAlreadyGrantedError` if the user already has the 'view' role in the group.
    - Raises `DatabaseError` if the database insertion fails.
    """

    if not verify_permission(token_payload.uid, group_id, "UPDATE_GROUP"):
        raise general_errors.PermissionDeniedError

    if check_group_id_exist(group_id) == False:
        raise general_errors.GroupNotFoundError

    previous_user_roles_in_target_group = (
        user_roles_db.select("roles(id)")
        .eq("uid", target_uid)
        .eq("group_id", group_id)
        .execute()
    )
    previous_user_roles_id = []

    for role in previous_user_roles_in_target_group.data:
        _role_id = role.get("roles", {}).get("id")
        previous_user_roles_id.append(_role_id)

    target_role_name = "view"

    target_role_id = role_name_to_id(target_role_name)

    if target_role_id in previous_user_roles_id:
        raise general_errors.RoleAlreadyGrantedError

    try:

        user_roles_db.insert(
            {
                "uid": target_uid,
                "group_id": group_id,
                "role_id": target_role_id,
            }
        ).execute()

    except Exception as e:
        group_logger.error(e)
        raise general_errors.DatabaseError

    response = get_user_details_by_uid(target_uid)

    return response
