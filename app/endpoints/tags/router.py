import jwt
from fastapi import APIRouter, Depends
from typing import Union
from pydantic import PositiveInt

from app.utils.access.schemas import User_Data

from .schemas import (
    Tag_update_data,
    Tag_create_data,
    Tag_data,
    Tag_query_response_data,
)
from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission, Token_Data
from app.utils.supabase import tag_info_db
from app.utils import errors as general_errors

from .services import get_all_tags_info_with_offset_and_limit, get_tag_info_by_id

router = APIRouter()
tags_logger = logger.getChild("tags")

"""
get all tags - done
get tags by id - done 
search tags - done
update tag info
add tag
delete tag
"""


@router.get("/all", tags=["tags", "admin"])
def get_all_tags(
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
) -> Tag_query_response_data:
    """
    Retrieves a paginated list of all tags.

    Functionality:
    - Fetches all tags from the database.
    - Supports pagination.

    Parameters:
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).

    Usage:
    This endpoint is public and does not require authentication.

    Returns:
    - A `Tag_query_response_data` object containing a list of tags and the total count.

    Error handling:
    - Raises `QueryError` if the database query fails.
    """

    response = get_all_tags_info_with_offset_and_limit(page, items_per_page)

    return response


@router.get("/search/{search_payload}", tags=["tags", "user"])
def search_tags(
    search_payload: str,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
) -> Tag_query_response_data:
    """
    Searches for tags by name or description.

    Functionality:
    - Performs a case-insensitive search for tags matching the search term in their name or description.
    - Returns a paginated list of matching tags.

    Parameters:
    - search_payload: The string to search for.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).

    Usage:
    This endpoint is public and does not require authentication.

    Returns:
    - A `Tag_query_response_data` object containing the list of found tags and the total count.

    Error handling:
    - Raises `DatabaseError` if the database query fails.
    """

    _offset = (page - 1) * items_per_page

    try:
        response = (
            tag_info_db.select("*", count="exact")
            .or_(f"name.ilike.%{search_payload}%, description.ilike.%{search_payload}%")
            .order("id")
            .offset(_offset)
            .limit(items_per_page)
            .execute()
        )

    except Exception as e:
        tags_logger.error(e)
        raise general_errors.DatabaseError

    return response


@router.get("/{tag_id}", tags=["tags", "user"])
def get_tag_by_uid(tag_id: str) -> Tag_data:
    """
    Retrieves information for a single tag by its ID.

    Functionality:
    - Fetches a tag's details using its unique ID.

    Parameters:
    - tag_id: The ID of the tag to retrieve.

    Usage:
    This endpoint is public and does not require authentication.

    Returns:
    - A `Tag_data` object with the details of the specified tag.

    Error handling:
    - Raises `QueryError` if the database query fails.
    - Raises `NotExistsError` if the tag is not found (implicitly from the service).
    """

    try:
        response = tag_info_db.select("*").eq("id", tag_id).execute().data[0]
    except Exception as e:
        tags_logger.error(e)
        raise general_errors.QueryError

    return response


@router.post("/{tag_id}/update", tags=["tags", "admin"])
def update_tag_info(
    tag_id: str,
    update_data: Tag_update_data,
    token_payload: User_Data = Depends(verify_token),
) -> Tag_data:
    """
    Updates an existing tag's information.

    Functionality:
    - Modifies the name or description of a tag.

    Parameters:
    - tag_id: The ID of the tag to update.
    - update_data: A `Tag_update_data` object with the fields to be updated.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`TAG_MANAGEMENT`).

    Returns:
    - A `Tag_data` object with the updated tag information.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `NotExistsError` if the tag does not exist.
    - Raises `DatabaseError` if the database update fails.
    """
    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "TAG_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    try:
        exist_data = tag_info_db.select("*").eq("id", tag_id).execute()
    except Exception as e:
        tags_logger.error(e)
        raise general_errors.DatabaseError

    if not exist_data.data:
        raise general_errors.NotExistsError

    # create update body
    # if the field is empty, do not update
    update_body = {}

    for key, value in update_data.model_dump().items():
        if value:
            update_body[key] = value

    try:
        tag_info_db.update(update_body).eq("id", tag_id).execute()

    except Exception as e:

        tags_logger.error(e)
        raise general_errors.DatabaseError

    # return the updated data
    response = get_tag_info_by_id(tag_id)

    return response


@router.post("/create", tags=["tags", "admin"])
def create_tag(
    create_data: Tag_create_data, token_payload: User_Data = Depends(verify_token)
) -> Tag_data:
    """
    Creates a new tag.

    Functionality:
    - Adds a new tag to the database with a name and an optional description.
    - Ensures that the tag name is unique.

    Parameters:
    - create_data: A `Tag_create_data` object with the new tag's details.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`TAG_MANAGEMENT`).

    Returns:
    - A `Tag_data` object representing the newly created tag.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `AlreadyExistsError` if a tag with the same name already exists.
    - Raises `DatabaseError` if the database insertion fails.
    """
    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "TAG_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    # check if the tag already exists
    try:
        exist_data = tag_info_db.select("*").eq("name", create_data.name).execute()
    except Exception as e:
        tags_logger.error(e)
        raise general_errors.DatabaseError

    if exist_data.data:
        raise general_errors.AlreadyExistsError

    # create update body
    # if the field is empty, do not update
    create_body = {}

    for key, value in create_data.model_dump().items():
        if value:
            create_body[key] = value

    try:
        new_tag_data = tag_info_db.insert(create_body).execute()

    except Exception as e:
        tags_logger.error(e)
        raise general_errors.DatabaseError

    tag_id = new_tag_data.data[0]["id"]

    # return the data that was created
    response = get_tag_info_by_id(tag_id)

    return response


@router.delete("/{tag_id}", tags=["tags", "admin"])
def delete_tag(
    tag_id: PositiveInt, token_payload: User_Data = Depends(verify_token)
) -> bool:
    """
    Deletes a tag.

    Functionality:
    - Removes a tag from the database by its ID.

    Parameters:
    - tag_id: The ID of the tag to delete.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`TAG_MANAGEMENT`).

    Returns:
    - `True` if the tag was successfully deleted.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `NotExistsError` if the tag does not exist.
    - Raises `DatabaseError` if the database deletion fails.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "TAG_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    try:
        exist_data = tag_info_db.select("*").eq("id", tag_id).execute()
    except Exception as e:
        tags_logger.error(e)
        raise general_errors.DatabaseError

    if not exist_data.data:
        raise general_errors.NotExistsError

    try:
        tag_info_db.delete().eq("id", tag_id).execute()
    except Exception as e:
        tags_logger.error(e)
        raise general_errors.DatabaseError

    return True
