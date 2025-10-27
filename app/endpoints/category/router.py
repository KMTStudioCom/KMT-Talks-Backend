import jwt
from typing import List, Union, Optional

from fastapi import APIRouter, Depends, UploadFile
from pydantic import PositiveInt

from app.utils.config import config
from app.utils.logger import logger
from app.utils.access import (
    verify_token,
    verify_permission,
    optional_verify_token,
)
from app.utils.access.schemas import Token_Data
from app.utils.access import User_Data
from app.utils.permission import get_roles_in_group
from app.utils.supabase import (
    category_info_db,
    category_courses_db,
    courses_db,
)
from app.utils.cloudflare import r2
from app.utils import errors as general_errors
from app.utils.permission import (
    role_name_to_id,
    check_role_id_exist,
    check_group_id_exist,
)

from .schemas import (
    Category_creation_data,
    Category_data,
    Category_query_data,
    Category_update_data,
)
from .services import (
    get_category_id_and_exist_check,
)

# Note: get_category_by_course_id import moved to avoid circular import
# from app.endpoints.courses.services import get_category_by_course_id, get_course_tags_by_course_id, get_course_tutors_by_course_id

router = APIRouter()

category_logger = logger.getChild("category")

"""
get all category - done
get category by id / name - done
create category - done
update category - done
delete category - done
"""


@router.get("/all", tags=["user"])
def get_all_category(
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
) -> Category_query_data:
    """
    Retrieves a paginated list of all categories.

    Functionality:
    - Fetches all available categories from the database.
    - Supports pagination to handle a large number of categories.

    Parameters:
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).

    Usage:
    This endpoint is public and does not require authentication.

    Returns:
    - A `Category_query_data` object containing a list of categories and the total count.

    Error handling:
    - Raises `DatabaseError` if the database query fails.
    """

    _offset = (page - 1) * items_per_page

    try:
        response = (
            category_info_db.select("*", count="exact")
            .order("id")
            .offset(_offset)
            .limit(items_per_page)
            .execute()
        )

    except Exception as e:
        category_logger.error(f"Error in getting all category: {e}")
        raise general_errors.DatabaseError

    return response


@router.get("/{category_payload}/info", tags=["user"])
def get_category_info(category_payload: Union[str, int]) -> Category_data:
    """
    Retrieves detailed information for a single category by its ID or name.

    Functionality:
    - Fetches a category's details, such as name, description, and icon.
    - Can look up the category using either its unique ID or its name.

    Parameters:
    - category_payload: The ID (integer) or name (string) of the category.

    Usage:
    This endpoint is public and does not require authentication.

    Returns:
    - A `Category_data` object with the details of the specified category.

    Error handling:
    - Raises `CategoryNotFoundError` if the category does not exist.
    - Raises `DatabaseError` if the database query fails.
    """

    category_id = get_category_id_and_exist_check(category_payload)

    try:
        response = category_info_db.select("*").eq("id", category_id).execute().data[0]
    except Exception as e:
        category_logger.error(f"Error in getting category info: {e}")
        raise general_errors.DatabaseError

    return response


@router.post("/create", tags=["admin"])
def create_category(
    category_payload: Category_creation_data,
    token_payload: User_Data = Depends(verify_token),
) -> Category_data:
    """
    Creates a new category.

    Functionality:
    - Adds a new category to the database with a name, description, and icon.
    - Ensures that the category name is unique.

    Parameters:
    - category_payload: A `Category_creation_data` object with the new category's details.
    - token_payload: The authenticated user's data, used for permission checking.

    Usage:
    Requires admin privileges (`CATEGORY_MANAGEMENT`).

    Returns:
    - A `Category_data` object representing the newly created category.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks the required permissions.
    - Raises `CategoryAlreadyExistError` if a category with the same name already exists.
    - Raises `DatabaseError` if the database insertion fails.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "CATEGORY_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    # check if category name already exist
    try:
        previous_category_data = (
            category_info_db.select("id", count="exact")
            .eq("name", category_payload.name)
            .execute()
        )
    except Exception as e:
        category_logger.error(f"Error in getting category info: {e}")
        raise general_errors.DatabaseError

    if previous_category_data.count > 0:
        raise general_errors.CategoryAlreadyExistError

    # insert category

    insert_body = category_payload.model_dump()

    try:
        response = category_info_db.insert(insert_body).execute().data[0]
    except Exception as e:
        category_logger.error(f"Error in creating category: {e}")
        raise general_errors.DatabaseError

    return response


@router.post("/{category_payload}/update", tags=["admin"])
def update_category(
    category_payload: Union[str, int],
    category_update_pyload: Category_update_data,
    token_payload: User_Data = Depends(verify_token),
) -> Category_data:
    """
    Updates an existing category's information.

    Functionality:
    - Modifies the name, description, or icon URI of a category.
    - Can identify the category to update by either its ID or name.

    Parameters:
    - category_payload: The ID (integer) or name (string) of the category to update.
    - category_update_pyload: A `Category_update_data` object with the fields to be updated.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`CATEGORY_MANAGEMENT`).

    Returns:
    - A `Category_data` object with the updated category information.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `EmptyPayloadError` if the update payload is empty.
    - Raises `CategoryNotFoundError` if the category does not exist.
    - Raises `DatabaseError` if the database update fails.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "CATEGORY_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    update_data = category_update_pyload.model_dump()

    for data in list(update_data.keys()):
        if update_data[data] == None:
            update_data.pop(data)

    if update_data == {}:
        raise general_errors.EmptyPayloadError

    category_id = get_category_id_and_exist_check(category_payload)

    try:
        response = (
            category_info_db.update(update_data).eq("id", category_id).execute().data[0]
        )
    except Exception as e:
        category_logger.error(f"Error in updating category: {e}")
        raise general_errors.DatabaseError

    return response


@router.delete("/{category_payload}", tags=["admin"])
def delete_category(
    category_payload: Union[str, int],
    token_payload: User_Data = Depends(verify_token),
):
    """
    Deletes a category.

    Functionality:
    - Removes a category from the database, identified by its ID or name.

    Parameters:
    - category_payload: The ID (integer) or name (string) of the category to delete.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`CATEGORY_MANAGEMENT`).

    Returns:
    - A dictionary with a "status" of "success" upon successful deletion.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `CategoryNotFoundError` if the category does not exist.
    - Raises `DatabaseError` if the database deletion fails.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "CATEGORY_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    category_id = get_category_id_and_exist_check(category_payload)

    try:
        response = category_info_db.delete().eq("id", category_id).execute()
    except Exception as e:
        category_logger.error(f"Error in deleting category: {e}")
        raise general_errors.DatabaseError

    return {"status": "success"}


@router.get("/{category_payload}/courses", tags=["user"])
def get_category_courses(
    category_payload: Union[str, int],
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    non_enabled_course: bool = False,
    token_payload: User_Data = Depends(optional_verify_token),
):
    """
    Retrieves a paginated list of courses belonging to a specific category.

    Functionality:
    - Fetches all courses associated with a given category, identified by its ID or name.
    - Supports pagination for the list of courses.

    Parameters:
    - category_payload: The ID (integer) or name (string) of the category.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).

    Usage:
    This endpoint is public and does not require authentication.

    Returns:
    - A paginated response object containing a list of course data and a total count.

    Error handling:
    - Raises `CategoryNotFoundError` if the category does not exist.
    - Raises `DatabaseError` if the database query fails.
    """
    if non_enabled_course:
        if token_payload is None:
            raise general_errors.PermissionDeniedError
        # Check if the user has permission to view non-enabled courses
        if not verify_permission(token_payload.uid, 0, "VIEW_NON_ENABLED_COURSES"):
            raise general_errors.PermissionDeniedError

    category_id = get_category_id_and_exist_check(category_payload)

    _offset = (page - 1) * items_per_page

    try:
        course_raw = (
            category_courses_db.select(
                "*, courses(*, tutor_info(*), tag_info(*))", count="exact"
            )
            .eq("category_id", category_id)
            .eq("courses.view_scope", "public")
            .order("course_id")
            .offset(_offset)
            .limit(items_per_page)
        )
        if not non_enabled_course:
            course_raw = course_raw.eq("courses.enable", True)
        course_raw = course_raw.execute()

    except Exception as e:
        category_logger.error(f"Error in getting category courses: {e}")
        raise general_errors.DatabaseError

    course_data = []

    for course in course_raw.data:
        course = course["courses"]
        course["tutors"] = course.pop("tutor_info")
        course["tags"] = course.pop("tag_info")
        # Import here to avoid circular import issues
        from app.endpoints.courses.services import get_category_by_course_id

        course["category"] = get_category_by_course_id(course["id"])

        # Set default banner_uri if None
        if course.get("banner_uri") is None:
            course["banner_uri"] = f"{config.FRONTEND_URL}/course/{course['id']}/og"

        course_data.append(course)

    response = {"data": course_data, "count": course_raw.count}

    return response


@router.get("/search/{search_payload}", tags=["user"])
def search_user(
    search_payload: str,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
) -> Category_query_data:
    """
    Searches for categories by name or description.

    Functionality:
    - Performs a case-insensitive search for categories matching the search term in their name or description.
    - Returns a paginated list of matching categories.

    Parameters:
    - search_payload: The string to search for.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).

    Usage:
    This endpoint is public and does not require authentication.

    Returns:
    - A `Category_query_data` object containing the list of found categories and the total count.

    Error handling:
    - Raises `DatabaseError` if the database query fails.
    """

    _offset = (page - 1) * items_per_page

    try:
        response = (
            category_info_db.select("*", count="exact")
            .or_(f"name.ilike.%{search_payload}%, description.ilike.%{search_payload}%")
            .order("id")
            .offset(_offset)
            .limit(items_per_page)
            .execute()
        )

    except Exception as e:
        category_logger.error(e)
        raise general_errors.DatabaseError

    return response
