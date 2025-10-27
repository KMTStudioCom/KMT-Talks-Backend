from uuid import UUID
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from fastapi import APIRouter, Depends, UploadFile
from typing import Literal, Union, Optional, List
from pydantic import PositiveInt

# from app.utils.access.schemas import User_Data
from app.utils.access import verify_permission
from app.utils.access.schemas import User_Data

# from .schemas import (
# )
from app.utils.logger import logger
from app.utils.access import (
    verify_token,
)

from app.utils.supabase import waitlist_db, user_info_db
from app.utils import errors as general_errors
from app.endpoints.auth.services import verify_external_token

router = APIRouter()
waitlist_logger = logger.getChild("waitlist")

"""
registr for new version 

"""


@router.post("/", tags=["waitlist", "user"])
def register_waitlist(token: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    """
    Registers the authenticated user for the waitlist.

    Functionality:
    - Verifies the user's external token.
    - Checks if the user is already on the waitlist to prevent duplicate entries.
    - Retrieves the user's email and adds their UID and email to the waitlist table.

    Parameters:
    - token: The user's external authentication token, passed as a Bearer token.

    Usage:
    Requires a valid external user authentication token.

    Returns:
    - The newly created waitlist entry for the user.

    Error handling:
    - Raises `UserAlreadyInWaitlistError` if the user is already registered.
    - Raises `DatabaseError` for any database-related failures.
    - Raises `InvalidToken` if the external token is invalid.
    """
    token_str = token.credentials

    token_payload: User_Data = verify_external_token(token_str)

    # check if the user is already in the waitlist
    try:
        waitlist_data = waitlist_db.select("*").eq("uid", token_payload.uid).execute()
    except Exception as e:
        waitlist_logger.error(f"Failed to check if user is in the waitlist: {e}")
        raise general_errors.DatabaseError

    if waitlist_data.data != []:
        raise general_errors.UserAlreadyInWaitlistError

    # get user email from user_info table
    try:
        user_info = user_info_db.select("email").eq("uid", token_payload.uid).execute()
        user_email = user_info.data[0].get("email") if user_info.data else None
    except Exception as e:
        waitlist_logger.error(f"Failed to get user email: {e}")
        raise general_errors.DatabaseError

    # add the user to the waitlist
    try:
        waitlist_db.insert(
            {"uid": token_payload.uid, "email": user_email}  # Add email to waitlist
        ).execute()
    except Exception as e:
        waitlist_logger.error(f"Failed to add user to the waitlist: {e}")
        raise general_errors.DatabaseError

    try:
        response = waitlist_db.select("*").eq("uid", token_payload.uid).execute()
    except Exception as e:
        waitlist_logger.error(f"Failed to get user from the waitlist: {e}")
        raise general_errors.DatabaseError

    return response.data[0]


@router.get("/", tags=["waitlist", "admin"])
def get_waitlist(
    token_payload: User_Data = Depends(verify_token),
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
):
    """
    Retrieves a paginated list of all users on the waitlist.

    Functionality:
    - Fetches all waitlist entries from the database, sorted by creation date.
    - Supports pagination.

    Parameters:
    - token_payload: The authenticated user's data for permission checking.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).

    Usage:
    Requires admin privileges (`GET_WAITLIST`).

    Returns:
    - A paginated response object containing a list of waitlist entries and a total count.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if the database query fails.
    """

    if verify_permission(token_payload.uid, 0, "GET_WAITLIST") == False:
        raise general_errors.PermissionDeniedError

    _offset = (page - 1) * items_per_page

    try:
        waitlist_data = (
            waitlist_db.select("*", count="exact")
            .order("created_at", desc=True)
            .offset(_offset)
            .limit(items_per_page)
            .execute()
        )
    except Exception as e:
        waitlist_logger.error(f"Failed to get waitlist data: {e}")
        raise general_errors.DatabaseError

    return waitlist_data
