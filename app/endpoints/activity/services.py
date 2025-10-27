from pydantic import PositiveInt

from app.utils.supabase import user_course_view_logs_db, user_content_view_logs_db
from app.utils.config import config
from app.utils.logger import logger
from app.utils import errors as general_errors

course_activity_logger = logger.getChild("course_activity")


def get_user_course_view_logs_by_course_id(
    uid: str,
    course_id: PositiveInt,
):
    """
    Get user course view logs for a specific course with optimized query
    """
    try:
        user_course_view_logs = (
            user_course_view_logs_db.select(
                "course_id, first_view_at, last_view_at, completed, completed_at, courses(name, description, banner_uri)"
            )
            .eq("uid", uid)
            .eq("course_id", course_id)
            .execute()
            .data
        )
    except Exception as e:
        course_activity_logger.error(
            f"Failed to get user course view logs for course {course_id}: {e}"
        )
        raise general_errors.DatabaseError

    return user_course_view_logs


def get_user_content_view_logs(
    uid: str,
    course_id: PositiveInt,
):
    """
    Get user content view logs for a specific course with optimized query
    """
    try:
        user_content_view_logs = (
            user_content_view_logs_db.select(
                "content_id, first_view_at, watched_second, total_watched_second, completed, completed_at, last_view_at"
            )
            .eq("uid", uid)
            .eq("course_id", course_id)
            .order("last_view_at", desc=True)  # Add ordering for better performance
            .execute()
            .data
        )
    except Exception as e:
        course_activity_logger.error(
            f"Failed to get user content view logs for course {course_id}: {e}"
        )
        raise general_errors.DatabaseError

    return user_content_view_logs


def get_user_course_view_logs_by_uid(
    uid: str,
    page: PositiveInt,
    items_per_page: PositiveInt,
):
    """
    Get user course view logs with pagination and optimized query
    """
    _offset = (page - 1) * items_per_page

    try:
        user_course_view_logs = (
            user_course_view_logs_db.select(
                "course_id, first_view_at, last_view_at, completed, completed_at, courses(name, description, banner_uri)"
            )
            .eq("uid", uid)
            .order("last_view_at", desc=True)
            .limit(items_per_page)
            .offset(_offset)
            .execute()
            .data
        )
    except Exception as e:
        course_activity_logger.error(f"Failed to get user course view logs: {e}")
        raise general_errors.DatabaseError

    return user_course_view_logs


def get_user_started_course_view_logs_by_uid(
    uid: str,
    page: PositiveInt,
    items_per_page: PositiveInt,
    all: bool = False,
):
    """
    Get courses for a user that have viewing history with the most recently viewed content information.
    Only returns courses that have last_view_content_info.

    Args:
        uid: User ID
        page: Page number for pagination
        items_per_page: Number of items per page

    Returns:
        List of course view logs with detailed information, filtered to only include courses with content viewing history
    """
    _offset = (page - 1) * items_per_page

    try:
        # First, get all content views for the user to determine which courses have viewing history
        # Order by last_view_at to get the most recent activity first
        user_content_views = (
            user_content_view_logs_db.select(
                "course_id, content_id, last_view_at, first_view_at, watched_second, total_watched_second, contents(title, description, order, summary, max_duration_seconds)"
            )
            .eq("uid", uid)
            .order("last_view_at", desc=True)
            .execute()
            .data
        )

        if not user_content_views:
            return []

        # Group content views by course_id and get the most recent one for each course
        course_recent_content = {}
        course_last_view_times = {}

        for content_view in user_content_views:
            course_id = content_view["course_id"]
            last_view_at = content_view["last_view_at"]

            # Keep track of the most recent content view for each course
            if course_id not in course_recent_content:
                course_recent_content[course_id] = content_view
                course_last_view_times[course_id] = last_view_at

        # Sort courses by last view time and apply pagination
        sorted_course_ids = sorted(
            course_recent_content.keys(),
            key=lambda cid: course_last_view_times[cid],
            reverse=True,
        )

        # Apply pagination to course IDs
        paginated_course_ids = sorted_course_ids[_offset : _offset + items_per_page]

        if not paginated_course_ids:
            return []

        # 取得課程詳細資料，根據 all 參數決定是否包含 enable=False
        course_query = (
            user_course_view_logs_db.select(
                "course_id, first_view_at, last_view_at, courses(name, description, banner_uri, enable)"
            )
            .eq("uid", uid)
            .in_("course_id", paginated_course_ids)
        )
        if not all:
            course_query = course_query.eq("courses.enable", True)
        course_details = course_query.execute().data

        # 建立 course_id 對應的詳細資料，排除 courses 欄位為 None 的資料
        course_details_map = {}
        for course in course_details:
            # courses 欄位有可能為 None，需防呆
            if course.get("courses") is not None:
                course_details_map[course["course_id"]] = course

        # 維持分頁順序組裝 response
        response = []
        for course_id in paginated_course_ids:
            course_detail = course_details_map.get(course_id)
            # 若 course_detail 為 None 或 courses 欄位為 None，跳過
            if not course_detail or course_detail.get("courses") is None:
                continue

            # 組裝課程資料
            courses_info = course_detail["courses"]
            course_data = {
                "course_id": course_id,
                "first_view_at": course_detail["first_view_at"],
                "last_view_at": course_detail["last_view_at"],
                "name": courses_info.get("name"),
                "description": courses_info.get("description"),
                "banner_uri": courses_info.get("banner_uri"),
            }

            # Set default banner_uri if None
            if course_data.get("banner_uri") is None:
                course_data["banner_uri"] = (
                    f"{config.FRONTEND_URL}/course/{course_id}/og"
                )

            # Add the most recent content info (guaranteed to exist since we filtered by it)
            content = course_recent_content[course_id]
            content_data = {
                "content_id": content["content_id"],
                "last_view_at": content["last_view_at"],
                "first_view_at": content["first_view_at"],
                "watched_second": content["watched_second"],
                "total_watched_second": content["total_watched_second"],
                "title": content["contents"]["title"],
                "description": content["contents"]["description"],
                "order": content["contents"]["order"],
                "summary": content["contents"]["summary"],
                "max_duration_seconds": content["contents"]["max_duration_seconds"],
            }

            course_data["last_view_content_info"] = content_data

            # # 若 all=True 且 enable=False，標記為已下架課程
            # if all and not course_data["enable"]:
            #     course_data["name"] = "已下架課程"

            response.append(course_data)

    except Exception as e:
        course_activity_logger.error(
            f"Failed to get user started course view logs: {e}"
        )
        raise general_errors.DatabaseError

    return response
