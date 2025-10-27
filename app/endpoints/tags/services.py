from pydantic import PositiveInt

from app.utils.logger import logger
from app.utils import errors as general_errors
from app.utils.supabase import tag_info_db

tags_logger = logger.getChild("tags")


def get_all_tags_info_with_offset_and_limit(
    page: PositiveInt, items_per_page: PositiveInt
):

    _offset = (page - 1) * items_per_page

    try:
        tags = (
            tag_info_db.select("*", count="exact")
            .order("id")
            .offset(_offset)
            .limit(items_per_page)
            .execute()
        )
    except Exception as e:
        # if the offset exceeds the total number of rows, return an empty list
        if e.code == "PGRST103":
            return {"data": [], "count": 0}

        tags_logger.error(f"Offset error or other query error: {e}")
        raise general_errors.QueryError

    return tags


def get_tag_info_by_id(tag_id: str):

    try:
        response = tag_info_db.select("*").eq("id", tag_id).execute()
    except Exception as e:
        tags_logger.error(e)
        raise general_errors.QueryError

    if len(response.data) == 0:
        raise general_errors.TutorNotExistsError

    return response.data[0]
