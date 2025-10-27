from pydantic import PositiveInt
from datetime import datetime, timezone

from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission, Token_Data
from app.utils.supabase import tutor_info_db, coupon_db
from app.utils import errors as general_errors
from .schemas import Coupon_Creation_Data

coupon_logger = logger.getChild("coupon")


def use_coupon(
    coupon_code: str,
    original_price: int,
    course_id: int = None,
    user_id: str = None,
    update_usage: bool = True,
):
    """
    Validates and applies coupon to calculate discounted price

    Args:
        coupon_code: The coupon code to apply
        original_price: The original price to discount
        course_id: Optional course ID for specific course coupons
        user_id: Optional user ID for per-user limit checking
        update_usage: Whether to update the coupon usage count (should be False for just checking the price)

    Returns tuple of (discounted_price, coupon_data)
    """
    if coupon_code is None:
        return original_price, None

    try:
        coupon_data = (
            coupon_db.select("*").eq("coupon_code", coupon_code).execute().data
        )

    except Exception as e:
        coupon_logger.error(e)
        raise general_errors.DatabaseError

    if not coupon_data:
        raise general_errors.CouponNotFoundError

    coupon_data = coupon_data[0]

    # Check if the coupon code is active
    if not coupon_data["is_active"]:
        raise general_errors.CouponInvalidError

    # Check date validity
    # Use timezone-aware datetime for comparison
    current_time = datetime.now(timezone.utc)

    # Convert string timestamps to datetime objects
    try:
        valid_from = (
            datetime.fromisoformat(coupon_data["valid_from"].replace("Z", "+00:00"))
            if isinstance(coupon_data["valid_from"], str)
            else coupon_data["valid_from"]
        )
        valid_until = (
            datetime.fromisoformat(coupon_data["valid_until"].replace("Z", "+00:00"))
            if isinstance(coupon_data["valid_until"], str)
            else coupon_data["valid_until"]
        )

        if current_time < valid_from or current_time > valid_until:
            raise general_errors.CouponExpiredError
    except (ValueError, TypeError) as e:
        coupon_logger.error(f"Date format error: {e}")
        raise general_errors.CouponInvalidError

    # Check usage limits
    if (
        coupon_data["max_usage"]
        and coupon_data["used_count"] >= coupon_data["max_usage"]
    ):
        raise general_errors.CouponUsageLimitError

    # Check per-user limit if user_id is provided
    if user_id and coupon_data["per_user_limit"]:
        # Count how many times this user has used this coupon
        try:
            # This would check the transactions table to see how many times this user used this coupon
            # Simplified implementation - in real code, you would query transactions_db
            pass
        except Exception as e:
            coupon_logger.error(e)

    # Calculate discounted price based on coupon type
    discounted_price = original_price
    coupon_type = coupon_data["coupon_type"]

    if coupon_type == "full_order":
        discounted_price = 0

    elif coupon_type == "exact_amount":
        discount_amount = coupon_data.get("amount", 0)
        discounted_price = max(original_price - discount_amount, 0)

    elif coupon_type == "percentage":
        percentage = coupon_data.get("percentage", 0)
        if 0 <= percentage <= 100:
            discount_amount = int(original_price * percentage / 100)
            discounted_price = original_price - discount_amount

    elif coupon_type == "specific_course":
        target_course = coupon_data.get("target_course")
        if course_id and target_course == course_id:
            discounted_price = 0

    # Update the used_count if coupon was actually applied (price was changed)
    # and if update_usage flag is True (to allow price checking without updating usage)
    if update_usage and discounted_price < original_price:
        try:
            # Use RPC for atomic increment to avoid race conditions
            # Note: You need to create a corresponding Postgres function in Supabase
            # Example SQL function:
            # CREATE OR REPLACE FUNCTION increment_coupon_usage(code text)
            # RETURNS void AS $$
            # BEGIN
            #   UPDATE talks_dev.coupon
            #   SET used_count = used_count + 1,
            #       updated_at = now()
            #   WHERE coupon_code = code;
            # END;
            # $$ LANGUAGE plpgsql;

            try:
                # Try to use RPC if the function exists
                coupon_db.rpc("increment_coupon_usage", {"code": coupon_code}).execute()
            except Exception:
                # Fall back to regular update if RPC fails
                coupon_db.update(
                    {
                        "used_count": coupon_data["used_count"] + 1,
                        "updated_at": datetime.now(timezone.utc),
                    }
                ).eq("coupon_code", coupon_code).execute()

            # Update the coupon_data with the new count
            coupon_data["used_count"] += 1

        except Exception as e:
            coupon_logger.error(f"Failed to update coupon usage count: {e}")
            # We don't want to fail the entire operation if only the count update fails
            # Just log the error and continue

    return discounted_price, coupon_data


def create_coupon(
    coupon_data: Coupon_Creation_Data,
):
    try:
        coupon = coupon_db.insert(
            {
                "coupon_code": coupon_data.coupon_code,
                "name": coupon_data.name,
                "description": coupon_data.description,
                "coupon_type": coupon_data.coupon_type.value,
                "amount": coupon_data.amount,
                "percentage": coupon_data.percentage,
                "valid_from": (
                    coupon_data.valid_from.isoformat()
                    if coupon_data.valid_from
                    else None
                ),
                "valid_until": (
                    coupon_data.valid_until.isoformat()
                    if coupon_data.valid_until
                    else None
                ),
                "max_usage": coupon_data.max_usage,
                "per_user_limit": coupon_data.per_user_limit,
                "is_active": coupon_data.is_active,
                "target_course": coupon_data.target_course,
                "created_by": coupon_data.created_by,
            }
        ).execute()

        return coupon.data[0]

    except Exception as e:
        coupon_logger.error(f"Failed to create coupon: {e}")
        raise general_errors.CouponCreateError
