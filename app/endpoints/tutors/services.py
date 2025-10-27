from pydantic import PositiveInt

from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission, Token_Data
from app.utils.supabase import tutor_info_db
from app.utils import errors as general_errors

tutors_logger = logger.getChild("tutors")


def get_all_tutors_info_with_offset_and_limit(
    page: PositiveInt, items_per_page: PositiveInt
):

    _offset = (page - 1) * items_per_page

    try:
        tutors = (
            tutor_info_db.select("*", count="exact")
            .order("id")
            .offset(_offset)
            .limit(items_per_page)
            .execute()
        )

    except Exception as e:
        # if the offset exceeds the total number of rows, return an empty list
        if e.code == "PGRST103":
            return {"data": [], "count": 0}

        tutors_logger.error(f"Offset error or other query error: {e}")
        raise general_errors.QueryError

    return tutors


def get_tutor_info_by_id(tutor_id: str):

    try:
        response = tutor_info_db.select("*").eq("id", tutor_id).execute()
    except Exception as e:
        tutors_logger.error(e)
        raise general_errors.QueryError

    if len(response.data) == 0:
        raise general_errors.TutorNotExistsError

    return response.data[0]
