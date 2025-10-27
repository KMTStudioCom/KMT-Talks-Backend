from app.utils.supabase import courses_db
from pydantic import PositiveInt
from typing import List, Union, Optional

from app.utils.config import config
from app.utils.logger import logger
from app.utils.supabase import (
    category_info_db,
    category_courses_db,
)
from app.utils import errors as general_errors

category_logger = logger.getChild("category")


def get_category_id_and_exist_check(category_payload: Union[str, int]) -> int:
    """
    get category id by category name or category id
    """

    try:
        category_id = int(category_payload)

    except ValueError:

        category_name = category_payload
        try:
            category_info = (
                category_info_db.select("id", count="exact")
                .eq("name", category_name)
                .execute()
            )

        except Exception as e:
            category_logger.error(f"Error in getting category info: {e}")
            raise general_errors.DatabaseError

        if category_info.count == 0:
            raise general_errors.CategoryNotFoundError

        return category_info.data[0]["id"]

    try:
        category_info = (
            category_info_db.select("id", count="exact").eq("id", category_id).execute()
        )

    except Exception as e:
        category_logger.error(f"Error in getting category info: {e}")
        raise general_errors.DatabaseError

    if category_info.count == 0:

        raise general_errors.CategoryNotFoundError

    return category_id
