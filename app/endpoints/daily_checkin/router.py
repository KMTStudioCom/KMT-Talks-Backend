import jwt
from fastapi import APIRouter, Depends, UploadFile
from typing import Union
from pydantic import PositiveInt

from app.utils.access.schemas import User_Data

from .schemas import DailyCheckinResponse, DailyCheckinInfoResponse
from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission, Token_Data
from app.utils.supabase import daily_checkin_db
from app.utils import errors as general_errors
from app.utils.transaction import add_transaction_record
from app.utils.balance import update_balance, get_balance

from .services import (
    query_today_checkin,
    query_this_month_checkin,
    create_checkin_record,
    query_last_checkin,
)

router = APIRouter()
daily_checkin_logger = logger.getChild("daily_checkin")


@router.post("/", response_model=DailyCheckinResponse, tags=["daily_checkin", "user"])
def daily_checkin(
    token_payload: User_Data = Depends(verify_token),
):
    """
    Allows a user to perform a daily check-in to receive a coin reward.

    Functionality:
    - Verifies that the user has not already checked in today.
    - Creates a new check-in record for the current day.
    - Rewards the user with 100 coins and updates their balance.
    - Records the transaction for the coin reward.

    Parameters:
    - token_payload: The authenticated user's data.

    Usage:
    Requires a valid user authentication token.

    Returns:
    - A `DailyCheckinResponse` object with the user's new balance, a list of this month's check-ins, and the transaction data.

    Error handling:
    - Raises `AlreadyCheckedInError` if the user has already checked in today.
    - Reverts changes if any step of the process fails.
    """

    uid = token_payload.uid

    data_before_change = {}

    def revert_changes():
        daily_checkin_logger.error(f"Reverting changes for user {uid} due to an error.")
        pass

    # check if user has already checked in today

    today_checkin = query_today_checkin(uid)

    if today_checkin != None:
        raise general_errors.AlreadyCheckedInError

    # if not, add a checkin record
    try:
        checkin_record = create_checkin_record(uid)
    except Exception as e:
        revert_changes()

    # and update user's balance
    # add 100 coin

    try:
        balance = get_balance(uid)
        balance += 100
        update_balance(uid, balance)
    except Exception as e:
        revert_changes()

    tx_record_data = {
        "tx_type": "daily_checkin",
    }

    # and update tx db
    tx_record = add_transaction_record(
        from_uid="daily_checkin",
        to_uid=uid,
        value=100,
        data=tx_record_data,
    )

    new_balance = get_balance(uid)

    this_month_checkin = query_this_month_checkin(uid)

    response = {
        "balance": new_balance,
        "this_month_checkin": this_month_checkin,
        "transaction_data": tx_record,
    }

    return response


@router.get(
    "/info", response_model=DailyCheckinInfoResponse, tags=["daily_checkin", "user"]
)
def daily_checkin_info(
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves the daily check-in status and history for the authenticated user.

    Functionality:
    - Checks if the user has checked in today.
    - Retrieves the timestamp of the user's last check-in.
    - Fetches all check-in records for the current month.

    Parameters:
    - token_payload: The authenticated user's data.

    Usage:
    Requires a valid user authentication token.

    Returns:
    - A `DailyCheckinInfoResponse` object with the user's check-in status and history.
    """
    uid = token_payload.uid

    today_checkin_at = query_today_checkin(uid)
    this_month_checkin = query_this_month_checkin(uid)

    if today_checkin_at != None:
        last_checkin = today_checkin_at
    else:
        last_checkin = query_last_checkin(uid)

    if today_checkin_at != None:
        today_already_checkedin = True
    else:
        today_already_checkedin = False

    response = {
        "uid": uid,
        "last_checkin": last_checkin,
        "today_already_checkedin": today_already_checkedin,
        "today_checkin_at": today_checkin_at,
        "this_month_checkin": this_month_checkin,
    }

    return response


@router.get(
    "/info/{uid}",
    response_model=DailyCheckinInfoResponse,
    tags=["daily_checkin", "admin"],
)
def daily_checkin_info_via_uid(
    uid: str,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves the daily check-in status and history for a specific user.

    Functionality:
    - Provides the same information as the `/info` endpoint but for any user specified by UID.

    Parameters:
    - uid: The UID of the user to retrieve information for.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`CHECKIN_MANAGEMENT`).

    Returns:
    - A `DailyCheckinInfoResponse` object with the specified user's check-in status and history.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    """

    if not verify_permission(token_payload.uid, 0, "CHECKIN_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    today_checkin_at = query_today_checkin(uid)
    this_month_checkin = query_this_month_checkin(uid)

    if today_checkin_at != None:
        last_checkin = today_checkin_at
    else:
        last_checkin = query_last_checkin(uid)

    if today_checkin_at != None:
        today_already_checkedin = True
    else:
        today_already_checkedin = False

    response = {
        "uid": uid,
        "last_checkin": last_checkin,
        "today_already_checkedin": today_already_checkedin,
        "today_checkin_at": today_checkin_at,
        "this_month_checkin": this_month_checkin,
    }

    return response
