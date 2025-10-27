import jwt
from fastapi import APIRouter, Depends, UploadFile
from typing import Union
from pydantic import PositiveInt

from app.utils.access.schemas import User_Data

from .schemas import (
    Tutor_create_data,
    Tutor_update_data,
    Tutor_data,
    Tutor_query_response_data,
)
from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission, Token_Data
from app.utils.supabase import tutor_info_db
from app.utils import errors as general_errors
from app.utils.cloudflare import r2

from .services import get_all_tutors_info_with_offset_and_limit, get_tutor_info_by_id

router = APIRouter()
tutors_logger = logger.getChild("tutors")

"""
get all tutors - done
get tutor by uid
search tutors - done
update tutor info - done
add tutor - done
delete tutor - done
upload tutor avatar
"""


@router.get("/all", tags=["tutors", "user"])
def get_all_tutors(
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
) -> Tutor_query_response_data:
    """
    Retrieves a paginated list of all tutors.

    Functionality:
    - Fetches all tutors from the database.
    - Supports pagination.

    Parameters:
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).

    Usage:
    This endpoint is public and does not require authentication.

    Returns:
    - A `Tutor_query_response_data` object containing a list of tutors and the total count.

    Error handling:
    - Raises `QueryError` if the database query fails.
    """

    response = get_all_tutors_info_with_offset_and_limit(page, items_per_page)

    return response


@router.get("/search/{search_payload}", tags=["tutors", "user"])
def search_tutors(
    search_payload: str,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
) -> Tutor_query_response_data:
    """
    Searches for tutors by name, description, or title.

    Functionality:
    - Performs a case-insensitive search for tutors matching the search term.
    - Returns a paginated list of matching tutors.

    Parameters:
    - search_payload: The string to search for.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).

    Usage:
    This endpoint is public and does not require authentication.

    Returns:
    - A `Tutor_query_response_data` object containing the list of found tutors and the total count.

    Error handling:
    - Raises `DatabaseError` if the database query fails.
    """

    _offset = (page - 1) * items_per_page

    try:
        response = (
            tutor_info_db.select("*", count="exact")
            .or_(
                f"name.ilike.%{search_payload}%, description.ilike.%{search_payload}%, title.ilike.%{search_payload}%"
            )
            .order("id")
            .offset(_offset)
            .limit(items_per_page)
            .execute()
        )

    except Exception as e:
        tutors_logger.error(e)
        raise general_errors.DatabaseError

    return response


@router.get("/{tutor_id}", tags=["tutors", "user"])
def get_tutor_by_uid(tutor_id: str) -> Tutor_data:
    """
    Retrieves information for a single tutor by their ID.

    Functionality:
    - Fetches a tutor's details using their unique ID.

    Parameters:
    - tutor_id: The ID of the tutor to retrieve.

    Usage:
    This endpoint is public and does not require authentication.

    Returns:
    - A `Tutor_data` object with the details of the specified tutor.

    Error handling:
    - Raises `QueryError` if the database query fails.
    - Raises `TutorNotExistsError` if the tutor is not found.
    """
    response = get_tutor_info_by_id(tutor_id)

    return response


@router.post("/{tutor_id}/update", tags=["tutors", "admin"])
def update_tutor_info(
    tutor_id: str,
    update_data: Tutor_update_data,
    token_payload: User_Data = Depends(verify_token),
) -> Tutor_data:
    """
    Updates an existing tutor's information.

    Functionality:
    - Modifies the details of a tutor, such as name, description, and avatar.

    Parameters:
    - tutor_id: The ID of the tutor to update.
    - update_data: A `Tutor_update_data` object with the fields to be updated.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`TUTOR_MANAGEMENT`).

    Returns:
    - A `Tutor_data` object with the updated tutor information.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `NotExistsError` if the tutor does not exist.
    - Raises `DatabaseError` if the database update fails.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "TUTOR_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    try:
        exist_data = tutor_info_db.select("*").eq("id", tutor_id).execute()
    except Exception as e:
        tutors_logger.error(e)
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
        tutor_info_db.update(update_body).eq("id", tutor_id).execute()

    except Exception as e:

        tutors_logger.error(e)
        raise general_errors.DatabaseError

    # return the updated data
    response = get_tutor_info_by_id(tutor_id)

    return response


@router.post("/create", tags=["tutors", "admin"])
def add_tutor(
    create_data: Tutor_create_data, token_payload: User_Data = Depends(verify_token)
) -> Tutor_data:
    """
    Creates a new tutor.

    Functionality:
    - Adds a new tutor to the database with their professional details.

    Parameters:
    - create_data: A `Tutor_create_data` object with the new tutor's information.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`TUTOR_MANAGEMENT`).

    Returns:
    - A `Tutor_data` object representing the newly created tutor.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if the database insertion fails.
    """
    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "TUTOR_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    try:
        new_tutor_data = tutor_info_db.insert(
            {
                "name": create_data.name,
                "title": create_data.title,
                "description": create_data.description,
                "avatar_uri": create_data.avatar_uri,
                "website": create_data.website,
            }
        ).execute()

    except Exception as e:
        tutors_logger.error(e)
        raise general_errors.DatabaseError

    tutor_id = new_tutor_data.data[0]["id"]

    # return the data that was created
    response = get_tutor_info_by_id(tutor_id)

    return response


@router.delete("/{tutor_id}", tags=["tutors", "admin"])
def delete_tutor(
    tutor_id: PositiveInt, token_payload: User_Data = Depends(verify_token)
) -> bool:
    """
    Deletes a tutor.

    Functionality:
    - Removes a tutor from the database by their ID.

    Parameters:
    - tutor_id: The ID of the tutor to delete.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`TUTOR_MANAGEMENT`).

    Returns:
    - `True` if the tutor was successfully deleted.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `NotExistsError` if the tutor does not exist.
    - Raises `DatabaseError` if the database deletion fails.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "TUTOR_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    try:
        exist_data = tutor_info_db.select("*").eq("id", tutor_id).execute()
    except Exception as e:
        tutors_logger.error(e)
        raise general_errors.DatabaseError

    if not exist_data.data:
        raise general_errors.NotExistsError

    try:
        tutor_info_db.delete().eq("id", tutor_id).execute()
    except Exception as e:
        tutors_logger.error(e)
        raise general_errors.DatabaseError

    return True


@router.post("/{tutor_id}/avatar", tags=["tutors", "admin"])
def upload_tutor_avatar(
    tutor_id: PositiveInt,
    image: UploadFile,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Uploads or updates a tutor's avatar image.

    Functionality:
    - Uploads an image file to R2 storage.
    - Updates the `avatar_uri` for the specified tutor in the database.

    Parameters:
    - tutor_id: The ID of the tutor whose avatar is being updated.
    - image: The avatar image file to upload.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`TUTOR_MANAGEMENT`).

    Returns:
    - The updated tutor data, including the new avatar URI.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if the database update fails.
    - R2 upload errors are handled within the `r2.upload_photo` service.
    """
    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "TUTOR_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    image_data = r2.upload_photo(image, 0, tutor_avatar=True)

    try:
        response = (
            tutor_info_db.update({"avatar_uri": image_data["uri"]})
            .eq("id", tutor_id)
            .execute()
            .data[0]
        )

    except Exception as e:
        tutors_logger.error(e)
        raise general_errors.DatabaseError

    return response
