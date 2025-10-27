import jwt
from fastapi import APIRouter, Depends, UploadFile
from typing import Literal, Union
from pydantic import PositiveInt
from datetime import datetime, timezone

from app.utils.access.schemas import User_Data

from .schemas import (
    Coupon_create_data,
    Coupon_update_data,
    Coupon_data,
    Coupon_query_response_data,
    CouponInfoResponse,
    CreateCouponResponse,
    UpdateCouponResponse,
    DisableCouponResponse,
    EmptyResponse,
)
from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission, Token_Data
from app.utils.supabase import coupon_db
from app.utils import errors as general_errors
from app.utils.cloudflare import r2

# from .services import get_all_tutors_info_with_offset_and_limit, get_tutor_info_by_id

router = APIRouter()
coupon_logger = logger.getChild("coupon")

"""
coupon
- get coupon info by code
- issue new coupon 
- get all coupons by page
- update coupon info
- disable coupon

"""


@router.get(
    "/{code}",
    response_model=Union[CouponInfoResponse, EmptyResponse],
    tags=["coupon", "user"],
)
def get_coupon_info(
    code: str,
    token_payload: User_Data = Depends(verify_token),
) -> Union[CouponInfoResponse, EmptyResponse]:
    """
    Retrieves information for a specific coupon by its code.

    Functionality:
    - Searches for a coupon using the provided coupon code
    - Returns detailed information about the coupon if found

    Parameters:
    - code: The coupon code to look up
    - token_payload: User token data containing the authenticated user's ID

    Usage:
    This endpoint requires a valid user authentication token.

    Returns:
    - If coupon exists: Complete coupon information
    - If coupon not found: Empty dictionary

    Error handling:
    - Raises DatabaseError if there is an issue querying the database
    """
    coupon_data = {}

    try:
        coupon_data = coupon_db.select("*").eq("coupon_code", code).execute().data

    except Exception as e:
        coupon_logger.error(e)
        raise general_errors.DatabaseError

    if coupon_data:
        return CouponInfoResponse(**coupon_data[0])
    else:
        return EmptyResponse()


@router.post("/", response_model=CreateCouponResponse, tags=["coupon", "admin"])
def create_coupon(
    data: Coupon_create_data,
    token_payload: User_Data = Depends(verify_token),
) -> CreateCouponResponse:
    """
    Creates a new coupon.

    Functionality:
    - Creates a new coupon with the provided information
    - The coupon code must be unique

    Parameters:
    - data: The coupon data to create
    - token_payload: User token data containing the authenticated user's ID

    Usage:
    This endpoint requires a valid user authentication token with proper permissions.

    Returns:
    - The created coupon information

    Error handling:
    - Raises PermissionDeniedError if the user doesn't have proper permissions
    - Raises DatabaseError if there is an issue with the database operation
    - Raises AlreadyExistsError if the coupon code already exists
    """
    # Check if the user has permission to create coupons
    if not verify_permission(token_payload.uid, 0, "COUPON_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    try:
        # Check if the coupon code already exists
        existing_coupon = (
            coupon_db.select("coupon_code")
            .eq("coupon_code", data.coupon_code)
            .execute()
            .data
        )

    except Exception as e:
        coupon_logger.error(e)
        raise general_errors.DatabaseError

    if existing_coupon:
        raise general_errors.AlreadyExistsError

    # Create the coupon
    coupon_data = dict(data)
    coupon_data["created_by"] = token_payload.uid
    current_time = datetime.now(timezone.utc)
    coupon_data["updated_at"] = current_time.isoformat()

    # 確保datetime字段被轉換為ISO格式字符串
    if isinstance(coupon_data["valid_from"], datetime):
        coupon_data["valid_from"] = coupon_data["valid_from"].isoformat()
    if isinstance(coupon_data["valid_until"], datetime):
        coupon_data["valid_until"] = coupon_data["valid_until"].isoformat()

    response = coupon_db.insert(coupon_data).execute().data

    if response:
        return response[0]
    else:
        raise general_errors.DatabaseError


@router.get("/", response_model=Coupon_query_response_data, tags=["coupon", "admin"])
def get_all_coupons(
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
) -> Coupon_query_response_data:
    """
    Retrieves all coupons with pagination.

    Functionality:
    - Fetches a paginated list of all coupons
    - Returns both the coupon data and the total count

    Parameters:
    - page: The page number to fetch (defaults to 1)
    - items_per_page: Number of items per page (defaults to 10)
    - token_payload: User token data containing the authenticated user's ID

    Usage:
    This endpoint requires a valid user authentication token with proper permissions.

    Returns:
    - A list of coupons and the total count

    Error handling:
    - Raises PermissionDeniedError if the user doesn't have proper permissions
    - Raises DatabaseError if there is an issue querying the database
    """
    # Check if the user has permission to view coupons
    if not verify_permission(token_payload.uid, 0, "COUPON_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    try:
        offset = (page - 1) * items_per_page

        # Get total count
        count_result = coupon_db.select("id", count="exact").execute()
        total_count = count_result.count if hasattr(count_result, "count") else 0

        # Get coupons with pagination
        coupons = (
            coupon_db.select("*")
            .order("created_at", desc=True)
            .range(offset, offset + items_per_page - 1)
            .execute()
            .data
        )

        return Coupon_query_response_data(data=coupons, count=total_count)

    except Exception as e:
        coupon_logger.error(e)
        raise general_errors.DatabaseError


@router.post(
    "/update/{code}", response_model=UpdateCouponResponse, tags=["coupon", "admin"]
)
def update_coupon(
    code: str,
    data: Coupon_update_data,
    token_payload: User_Data = Depends(verify_token),
) -> UpdateCouponResponse:
    """
    Updates an existing coupon.

    Functionality:
    - Updates the coupon information for a specific coupon code
    - Only updates the fields that are provided

    Parameters:
    - code: The coupon code to update
    - data: The coupon data to update
    - token_payload: User token data containing the authenticated user's ID

    Usage:
    This endpoint requires a valid user authentication token with proper permissions.

    Returns:
    - The updated coupon information

    Error handling:
    - Raises PermissionDeniedError if the user doesn't have proper permissions
    - Raises CouponNotFoundError if the coupon code doesn't exist
    - Raises DatabaseError if there is an issue with the database operation
    """
    # Check if the user has permission to update coupons
    if not verify_permission(token_payload.uid, 0, "COUPON_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    try:
        # Check if the coupon exists
        existing_coupon = coupon_db.select("*").eq("coupon_code", code).execute().data

    except Exception as e:
        coupon_logger.error(e)
        raise general_errors.DatabaseError

    if not existing_coupon:
        raise general_errors.CouponNotFoundError

    # Update the coupon
    update_data = {}
    for k, v in dict(data).items():
        if v is not None:
            update_data[k] = None if v == -1 or v == 0 else v

    current_time = datetime.now(timezone.utc)
    update_data["updated_at"] = current_time.isoformat()

    # 確保datetime字段被轉換為ISO格式字符串
    if "valid_from" in update_data and isinstance(update_data["valid_from"], datetime):
        update_data["valid_from"] = update_data["valid_from"].isoformat()
    if "valid_until" in update_data and isinstance(
        update_data["valid_until"], datetime
    ):
        update_data["valid_until"] = update_data["valid_until"].isoformat()

    response = coupon_db.update(update_data).eq("coupon_code", code).execute().data

    if response:
        return response[0]
    else:
        raise general_errors.DatabaseError


@router.post(
    "/disable/{code}", response_model=DisableCouponResponse, tags=["coupon", "admin"]
)
def disable_coupon(
    code: str,
    token_payload: User_Data = Depends(verify_token),
) -> DisableCouponResponse:
    """
    Disables a coupon.

    Functionality:
    - Sets the is_active flag to False for a specific coupon

    Parameters:
    - data: Contains the coupon_code to disable
    - token_payload: User token data containing the authenticated user's ID

    Usage:
    This endpoint requires a valid user authentication token with proper permissions.

    Returns:
    - The updated coupon information

    Error handling:
    - Raises PermissionDeniedError if the user doesn't have proper permissions
    - Raises CouponNotFoundError if the coupon code doesn't exist
    - Raises DatabaseError if there is an issue with the database operation
    """
    # Check if the user has permission to disable coupons
    if not verify_permission(token_payload.uid, 0, "COUPON_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    try:
        # Check if the coupon exists
        existing_coupon = coupon_db.select("*").eq("coupon_code", code).execute().data

    except Exception as e:
        coupon_logger.error(e)
        raise general_errors.DatabaseError

    if not existing_coupon:
        raise general_errors.CouponNotFoundError

    # Check if the coupon is already disabled
    if not existing_coupon[0]["is_active"]:
        raise general_errors.CouponAlreadyDisabledError

    # Disable the coupon
    current_time = datetime.now(timezone.utc)
    update_data = {"is_active": False, "updated_at": current_time.isoformat()}

    try:
        response = coupon_db.update(update_data).eq("coupon_code", code).execute().data

    except Exception as e:
        coupon_logger.error(e)
        raise general_errors.DatabaseError

    if response:
        return DisableCouponResponse(
            success=True, coupon_code=code, deleted_at=current_time
        )
    else:
        raise general_errors.DatabaseError
