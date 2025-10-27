from app.utils.config import config
from app.utils.logger import logger
from app.utils import errors as general_errors

from app.utils.supabase import (
    transactions_db,
    coupon_db,
    user_unlocked_courses_db,
    user_info_db,
)

balance_logger = logger.getChild("balance")


def get_balance(uid: str):
    try:
        response = (
            user_info_db.select("balance")
            .eq("uid", uid)
            .execute()
            .data[0]
            .get("balance")
        )
    except Exception as e:
        balance_logger.error(e)
        raise general_errors.QueryError

    return response


def update_balance(uid: str, new_balance: int):
    try:
        response = (
            user_info_db.update({"balance": new_balance}).eq("uid", uid).execute()
        )
    except Exception as e:
        balance_logger.error(e)
        raise general_errors.UpdateBalanceError

    return response
