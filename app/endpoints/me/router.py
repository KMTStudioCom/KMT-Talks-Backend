from uuid import UUID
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

from app.utils.supabase import user_info_db
from app.utils import errors as general_errors

router = APIRouter()
self_info_logger = logger.getChild("self_info")


@router.post("/", tags=["self_info", "user"])
def get_self_info(token_payload: User_Data = Depends(verify_token)):
    """
    Retrieves the profile information of the authenticated user.

    Functionality:
    - Fetches the user's own profile data, such as UID, name, email, and avatar.

    Parameters:
    - token_payload: The authenticated user's data, automatically extracted from the token.

    Usage:
    Requires a valid user authentication token. This is the standard endpoint for a user to get their own profile.

    Returns:
    - A dictionary containing the user's profile information.

    Error handling:
    - Raises `DatabaseError` if the database query fails.
    - Raises `InvalidToken` if the token is invalid (handled by `verify_token`).
    """
    try:
        info = (
            user_info_db.select("uid, name, email, full_name, avatar_uri")
            .eq("uid", token_payload.uid)
            .execute()
        )
    except Exception as e:
        self_info_logger.error(e)
        raise general_errors.DatabaseError

    response = info.data[0]

    return response
