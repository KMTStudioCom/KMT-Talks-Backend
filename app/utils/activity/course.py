from app.utils.supabase import user_content_view_logs_db, user_course_view_logs_db
from app.utils.logger import logger

from app.utils import errors as general_errors

course_activity_logger = logger.getChild("course_activity")


def recored_content_view(
    uid: str,
    content_id: int,
    course_id: int,
    add_total_watched_second: int = 0,
    watched_second: int = 0,
) -> bool:

    previous_view_data = (
        user_content_view_logs_db.select("*")
        .eq("uid", uid)
        .eq("content_id", content_id)
        .execute()
        .data
    )

    previous_total_watched_second = 0

    if previous_view_data:
        previous_total_watched_second = previous_view_data[0].get(
            "total_watched_second"
        )

    course_activity_logger.debug("recored_content_view")
    course_activity_logger.debug(
        f"uid: {uid}, content_id: {content_id}, course_id: {course_id}"
    )
    course_activity_logger.debug(f"previous_total_watched_second: {previous_view_data}")

    if previous_total_watched_second != 0:
        # previous_total_watched_second = previous_total_watched_second[0].get("total_watched_second")
        add_total_watched_second += previous_total_watched_second

    upsert_data = {
        "uid": uid,
        "content_id": content_id,
        "course_id": course_id,
        "total_watched_second": add_total_watched_second,
        "watched_second": watched_second,
        "last_view_at": "now()",
    }

    try:
        user_content_view_logs_db.upsert(upsert_data).execute()

    except Exception as e:
        course_activity_logger.error(f"failed to record content view:")
        course_activity_logger.error(f"uid: {uid}")
        course_activity_logger.error(
            f"content_id: {content_id}, course_id: {course_id}"
        )
        course_activity_logger.error(
            f"watched_second: {watched_second}, add_total_watched_second: {add_total_watched_second}"
        )
        course_activity_logger.error(e)
        raise general_errors.DatabaseError
    return True


def record_course_view(uid: str, course_id: int) -> bool:
    upsert_data = {
        "uid": uid,
        "course_id": course_id,
        "last_view_at": "now()",
    }

    try:
        user_course_view_logs_db.upsert(upsert_data).execute()

    except Exception as e:
        course_activity_logger.error(f"failed to insert user content view logs: {e}")
        course_activity_logger.error(f"upsert data: {upsert_data}")
        raise general_errors.DatabaseError

    return True


def get_user_course_status(uid: str, course_id: int):
    try:
        user_course_status = (
            user_course_view_logs_db.select("*")
            .eq("uid", uid)
            .eq("course_id", course_id)
            .execute()
            .data
        )

    except IndexError:
        raise general_errors.NotExistsError

    except Exception as e:
        course_activity_logger.error(e)
        raise general_errors.DatabaseError

    user_course_status[0].pop("id")
    user_course_status[0].pop("uid")

    response = {"status": "success", "data": user_course_status[0]}

    return response


def get_user_content_status(uid: str, content_id: int):
    try:
        user_content_status = (
            user_content_view_logs_db.select("*")
            .eq("uid", uid)
            .eq("content_id", content_id)
            .execute()
            .data
        )

    except IndexError:
        raise general_errors.NotExistsError

    except Exception as e:
        course_activity_logger.error(e)
        raise general_errors.DatabaseError

    user_content_status[0].pop("id")
    user_content_status[0].pop("uid")
    # user_content_status[0].pop("content_id")

    response = user_content_status[0]

    return response
