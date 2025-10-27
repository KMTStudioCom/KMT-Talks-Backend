from uuid import UUID
import jwt
from fastapi import APIRouter, Depends, UploadFile
from typing import Literal, Union, Optional, List
from pydantic import PositiveInt

# from app.utils.access.schemas import User_Data
from app.utils.access.schemas import User_Data

from .schemas import (
    Portfolio_Update_Data,
    Portfolio_Response_Data,
    Portfolio_General_Info,
)
from app.utils.logger import logger
from app.utils.access import (
    verify_token,
    verify_permission,
    Token_Data,
    optional_verify_token,
)

# from app.utils.supabase import tutor_info_db
from app.utils import errors as general_errors
from app.utils.redis import (
    add_portfolio_cache,
    get_portfolio_cache,
    delete_portfolio_cache,
)

from .services import (
    get_general_info_by_uid,
    get_archivement_list_by_uid,
    get_recent_talks_activity_list_by_uid,
    get_recent_events_activity_list_by_uid,
    update_portfolio_by_uid,
)

router = APIRouter()
portfolio_logger = logger.getChild("portfolio")

"""
get portfolio info by uid / me
update portfolio

portfolio return data:

general_info:
uid
display_name
display_description
display_link

archivement_list:
name
description
icon
date

recent_talks_activity_list:
course_name 
process percentage
current_chapter
course_link
course_image

recent_events_activity_list:
event_name
event_description
event_date
event_location
evnet_link

"""

"""
table schema

uuid
alias
display_name
display_description
display_link


"""


@router.get(
    "/{payload}", response_model=Portfolio_Response_Data, tags=["portfolio", "user"]
)
def get_portfolio_info(
    payload: Optional[UUID] | Literal["me"] = None,
    token_payload: User_Data = Depends(optional_verify_token),
):
    """
    Portfolio information endpoint to retrieve user portfolio data.

    Functionality:
    - Retrieves general portfolio information for a specific user
    - Retrieves user's achievement list
    - Retrieves user's recent talks activity list
    - Retrieves user's recent events activity list

    Parameters:
    - payload: User ID (UUID), 'me' for current user, or None (defaults to current user)
    - token_payload: Optional user token data for authentication

    Usage:
    This endpoint can be used with or without authentication.
    When using 'me' or no payload, a valid JWT token is required in the request header.

    Returns:
    - Response with the following structure:
      * general_info: Basic user profile information
      * archivement_list: List of user achievements
      * recent_talks_activity_list: List of recent talk activities
      * recent_events_activity_list: List of recent event activities

    Error handling:
    - If 'me' is specified but no valid token is provided: raises InvalidPayloadError
    """

    target = payload

    if target is None or target == "me":
        try:
            target = token_payload.uid
        except Exception as e:
            portfolio_logger.error(f"Failed to get user ID from token: {e}")
            raise general_errors.InvalidPayloadError

    if target is None:
        raise general_errors.InvalidPayloadError

    # Try to get data from cache first
    cached_data = get_portfolio_cache(str(target))
    if cached_data:
        portfolio_logger.debug(f"Returning cached portfolio data for user {target}")
        return cached_data

    # If cache miss, get data from database
    portfolio_logger.debug(f"Cache miss for user {target}, fetching from database")
    general_info = get_general_info_by_uid(target)
    archivement_list = get_archivement_list_by_uid(target)
    recent_talks_activity_list = get_recent_talks_activity_list_by_uid(target)
    recent_events_activity_list = get_recent_events_activity_list_by_uid(target)

    response_data = {
        "general_info": general_info,
        "archivement_list": archivement_list,
        "recent_talks_activity_list": recent_talks_activity_list,
        "recent_events_activity_list": recent_events_activity_list,
    }

    # Store in cache
    try:
        if add_portfolio_cache(str(target), response_data):
            portfolio_logger.debug(f"Added portfolio data to cache for user {target}")
    except Exception as e:
        # RedisError is an HTTPException instance, not a class
        portfolio_logger.warning(
            f"Failed to cache portfolio data for user {target}: {e}"
        )
        # Continue despite cache error - the data is still valid

    return response_data


@router.post(
    "/update", response_model=Portfolio_General_Info, tags=["portfolio", "user"]
)
def update_portfolio(
    payload: Portfolio_Update_Data, token_payload: User_Data = Depends(verify_token)
):
    """
    Portfolio update endpoint for modifying user portfolio information.

    Functionality:
    - Updates user portfolio information based on provided data
    - Invalidates any existing cache for the user
    - Returns the updated general portfolio information

    Parameters:
    - payload: Updated portfolio data in Portfolio_Update_Data format
    - token_payload: User token data containing the user ID (uid)

    Usage:
    This endpoint requires a valid user authentication token.
    Please include a valid JWT token in the request header.

    Returns:
    - Updated general portfolio information for the user
    """

    update_portfolio_by_uid(token_payload.uid, payload)

    # Invalidate cache after update
    try:
        if delete_portfolio_cache(str(token_payload.uid)):
            portfolio_logger.debug(
                f"Deleted portfolio cache for user {token_payload.uid} after update"
            )
    except Exception as e:
        # RedisError is an HTTPException instance, not a class
        portfolio_logger.warning(
            f"Failed to delete portfolio cache for user {token_payload.uid}: {e}"
        )
        # Continue despite cache error - the database was updated successfully

    response = get_general_info_by_uid(token_payload.uid)

    return response
