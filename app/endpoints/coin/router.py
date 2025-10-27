import re
import jwt
from fastapi import APIRouter, Depends, UploadFile
from typing import Literal, Union
from pydantic import PositiveInt
from uuid import UUID

from app.utils.access.schemas import User_Data

from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission, Token_Data
from app.utils.supabase import user_info_db
from app.utils import errors as general_errors
from app.utils.cloudflare import r2

from .schemas import UserBalanceResponse


router = APIRouter()
coin_logger = logger.getChild("coin")

"""
get balance by uid/me

"""


@router.get(
    "/balance/{payload}", response_model=UserBalanceResponse, tags=["coin", "user"]
)
def get_user_balance(
    payload: UUID | Literal["me"],
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves a user's coin balance.

    Functionality:
    - Gets the coin balance for the specified user or the authenticated user
    - If requesting another user's balance, permission check is performed

    Parameters:
    - payload: Either "me" to get the authenticated user's balance, or a user ID
    - token_payload: User token data containing the authenticated user's ID

    Usage:
    This endpoint requires a valid user authentication token.
    Use "me" as the payload to get your own balance.

    Returns:
    - User's coin balance data with the following fields:
      * uid: User's unique identifier
      * balance: Current coin balance

    Error handling:
    - Raises PermissionDeniedError if requesting another user's balance without permission
    - Raises QueryError if the database query fails
    """
    if payload == "me":
        uid = token_payload.uid
    else:
        uid = payload

    if uid != token_payload.uid:
        verify_permission(token_payload.uid, 0, "QUERY_USER_BALANCE")

    # check if uid is valid uuid using regex
    # if not re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", uid):
    #     raise general_errors.InvalidUUIDError

    try:
        response = user_info_db.select("uid, balance").eq("uid", uid).execute()
    except Exception as e:
        coin_logger.error(f"Failed to get balance for user {uid}: {e}")
        raise general_errors.QueryError

    if response.data == []:
        raise general_errors.UserNotFoundError

    response = response.data[0]

    return response
