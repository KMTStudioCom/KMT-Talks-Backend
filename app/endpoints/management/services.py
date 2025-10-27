import jwt
from pydantic import PositiveInt
import supabase
import time
import copy
import random
from datetime import date

from app.utils.supabase import (
    courses_db,
    user_info_db,
    private_courses_viewable_db,
    user_roles_db,
    tutor_info_db,
    tag_info_db,
    content_view_mins_db,
    supabase,
)

from app.utils import errors as general_errors
from app.utils.config import config
from app.utils.cloudflare.stream import get_signed_video_link
from app.utils.logger import logger
from app.endpoints.courses.services import (
    get_course_tutors_by_course_id,
    get_course_tags_by_course_id,
    get_category_by_course_id,
)

management_logger = logger.getChild("management")


def _process_courses_with_relations(courses):
    """
    Helper function to process courses data and transform JOIN results to expected format
    """
    response = copy.deepcopy(courses)

    for course in response:
        # Transform tutor_info array to tutors
        course["tutors"] = course.pop("tutor_info", [])

        # Transform tag_info array to tags
        course["tags"] = course.pop("tag_info", [])

        # Transform category_courses to category
        category_courses = course.pop("category_courses", [])
        course["category"] = (
            category_courses[0].get("category_info") if category_courses else None
        )

        # Set default banner_uri if None
        if course.get("banner_uri") is None:
            course["banner_uri"] = f"{config.FRONTEND_URL}/course/{course['id']}/og"

    return response


def get_courses_with_relations(
    course_ids: list = None,
    limit: int = None,
    enable_filter: bool = None,
    order_by: str = "created_at",
):
    """
    Generic function to fetch courses with their relations (tutors, tags, category) in a single query

    Args:
        course_ids: List of course IDs to filter by
        limit: Maximum number of courses to return
        enable_filter: Filter by enable status (True/False/None for no filter)
        order_by: Field to order by

    Returns:
        List of courses with tutors, tags, and category data
    """
    try:
        # Use JOIN to fetch all related data in a single query
        query = courses_db.select(
            "*, tutor_info(*), tag_info(*), category_courses(category_info(*))"
        )

        # Apply filters
        if course_ids:
            query = query.in_("id", course_ids)
        if enable_filter is not None:
            query = query.eq("enable", enable_filter)

        query = query.eq("view_scope", "public")

        # Apply ordering and limit
        query = query.order(order_by, desc=True)
        if limit:
            query = query.limit(limit)

        courses = query.execute().data

        management_logger.info(f"fetched {len(courses)} courses with relations")

    except Exception as e:
        management_logger.error(f"Failed to get course data: {str(e)}")
        raise general_errors.DatabaseError

    if course_ids and len(courses) == 0:
        raise general_errors.CourseNotFoundError

    return _process_courses_with_relations(courses)


def get_course_by_id(course_id: int):
    try:
        course = courses_db.select("*").eq("id", course_id).execute().data[0]
    except Exception as e:
        management_logger.error(e)
        raise general_errors.QueryError

    if len(course) == 0:
        raise general_errors.CourseNotFoundError

    return course[0]


def get_course_by_id_list(course_id_list: list):
    management_logger.info(f"course_id_list: {course_id_list}")
    return get_courses_with_relations(course_ids=course_id_list)


def get_latest_courses(limit: int):
    return get_courses_with_relations(limit=limit, enable_filter=True)


def get_random_courses(limit: int):
    return get_courses_with_relations(limit=limit)


def get_truly_random_courses(limit: int):
    """
    Get truly random courses using a more efficient approach
    """
    try:
        # First, get the count of available courses
        count_result = (
            courses_db.select("id", count="exact")
            .eq("view_scope", "public")
            .eq("enable", True)
            .limit(1)
            .execute()
        )

        total_courses = count_result.count if count_result.count else 0

        if total_courses == 0:
            return []

        if total_courses <= limit:
            # If we have fewer courses than requested, return all
            courses = (
                courses_db.select(
                    "*, tutor_info(*), tag_info(*), category_courses(category_info(*))"
                )
                .eq("view_scope", "public")
                .eq("enable", True)
                .execute()
                .data
            )
        else:
            # Get a larger sample and randomize client-side
            sample_size = min(limit * 3, total_courses)

            # Use different offsets to get variety
            offset = random.randint(0, max(0, total_courses - sample_size))

            courses = (
                courses_db.select(
                    "*, tutor_info(*), tag_info(*), category_courses(category_info(*))"
                )
                .eq("view_scope", "public")
                .eq("enable", True)
                .order("id")  # Use a consistent ordering
                .offset(offset)
                .limit(sample_size)
                .execute()
                .data
            )

            # Randomize and take the required number
            random.shuffle(courses)
            courses = courses[:limit]

        management_logger.info(
            f"Selected {len(courses)} random courses from {total_courses} available"
        )

    except Exception as e:
        management_logger.error(f"Failed to get random course data: {str(e)}")
        raise general_errors.DatabaseError

    return _process_courses_with_relations(courses)


def get_popular_courses(limit: int):
    """
    Get popular courses based on view metrics
    For now, this uses creation date as a proxy for popularity
    TODO: Implement actual popularity metrics based on view counts, ratings, etc.
    """
    try:
        # For now, return most recently created enabled courses
        # This could be enhanced to use actual popularity metrics
        courses = (
            courses_db.select(
                "*, tutor_info(*), tag_info(*), category_courses(category_info(*))"
            )
            .eq("view_scope", "public")
            .eq("enable", True)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
            .data
        )
        management_logger.info(f"popular courses: {courses}")
    except Exception as e:
        management_logger.error(f"Failed to get popular course data: {str(e)}")
        raise general_errors.DatabaseError

    return _process_courses_with_relations(courses)


def get_suggested_courses(limit: int):
    """
    Get suggested courses for users
    For now, this returns random courses
    TODO: Implement personalized suggestions based on user behavior
    """
    # For now, use random courses as suggestions
    # This could be enhanced with ML-based recommendations
    return get_truly_random_courses(limit)


def process_landing_page_blocks(blocks):
    """
    Efficiently process multiple landing page blocks to minimize database queries

    Args:
        blocks: List of landing page block configurations

    Returns:
        List of processed blocks with course data populated
    """
    # Handle case where blocks might be a string or not a list
    if isinstance(blocks, str):
        management_logger.warning(
            f"Received string instead of list for blocks: {blocks}"
        )
        return []

    if not isinstance(blocks, list):
        management_logger.warning(f"Received non-list type for blocks: {type(blocks)}")
        return []

    # Group blocks by type to minimize queries
    manual_course_ids = []
    block_processing_plan = []

    for i, block in enumerate(blocks):
        # Ensure block is a dictionary
        if not isinstance(block, dict):
            management_logger.warning(
                f"Block at index {i} is not a dictionary: {type(block)}"
            )
            continue

        block_type = block.get("type")
        if not block_type:
            management_logger.warning(
                f"Block at index {i} missing 'type' field: {block}"
            )
            continue

        if block_type == "manual":
            courses = block.get("courses", [])
            manual_course_ids.extend(courses)
            block_processing_plan.append((i, block_type, courses))
        else:
            max_courses = block.get("max_courses", 10)
            block_processing_plan.append((i, block_type, max_courses))

    # Pre-fetch all manual courses in a single query
    manual_courses_data = {}
    if manual_course_ids:
        try:
            courses = get_course_by_id_list(list(set(manual_course_ids)))
            manual_courses_data = {course["id"]: course for course in courses}
        except Exception as e:
            management_logger.error(f"Failed to fetch manual courses: {e}")
            # Continue with empty manual_courses_data

    # Process blocks
    response = []
    for i, block in enumerate(blocks):
        processed_block = block.copy()
        block_type = processed_block["type"]

        if block_type == "manual":
            course_ids = processed_block["courses"]
            courses_data = [
                manual_courses_data.get(course_id)
                for course_id in course_ids
                if manual_courses_data.get(course_id)
            ]
            processed_block["courses"] = courses_data

        elif block_type == "latest":
            max_courses = processed_block["max_courses"]
            courses_data = get_latest_courses(max_courses)
            processed_block["courses"] = courses_data
            processed_block.pop("max_courses")

        elif block_type == "popular":
            max_courses = processed_block["max_courses"]
            courses_data = get_popular_courses(max_courses)
            processed_block["courses"] = courses_data
            processed_block.pop("max_courses")

        elif block_type == "random":
            max_courses = processed_block["max_courses"]
            courses_data = get_truly_random_courses(max_courses)
            processed_block["courses"] = courses_data
            processed_block.pop("max_courses")

        elif block_type == "suggest":
            max_courses = processed_block["max_courses"]
            courses_data = get_suggested_courses(max_courses)
            processed_block["courses"] = courses_data
            processed_block.pop("max_courses")

        # Remove the type field from the response
        processed_block.pop("type")
        response.append(processed_block)

    return response


####################################################################################################
#     users related
def get_all_users_info_with_offset_and_limit(
    page: PositiveInt,
    items_per_page: PositiveInt,
):
    _offset = (page - 1) * items_per_page

    users = (
        user_info_db.select("*", count="exact")
        .limit(items_per_page)
        .offset(_offset)
        .execute()
    )

    return users


def get_user_details_by_uid(uid: str):
    try:
        user = user_info_db.select("*").eq("uid", uid).execute().data[0]
    except Exception as e:
        management_logger.error(e)
        raise general_errors.QueryError

    try:
        user_private_courses = (
            private_courses_viewable_db.select("*").eq("user_id", uid).execute().data
        )
    except Exception as e:
        management_logger.error(e)
        raise general_errors.QueryError

    # get all groups that the user is in
    try:
        # 查詢用戶的群組和角色
        query_response = (
            user_roles_db.select(
                "groups(id, name, description, owner, enable, banner_uri, icon_uri, tags, view_scope), roles(id,name)"
            )
            .eq("uid", uid)
            .execute()
        )
    except Exception as e:
        management_logger.error(f"Error fetching user groups: {e}")
        raise general_errors.QueryError

    # 獲取查詢結果
    groups_data = query_response.data

    # 構建結果字典，移除重複的群組
    response = {}
    for group in groups_data:

        group_info = group.get("groups", {})
        group_id = group_info.get("id")
        group_name = group_info.get("name")
        group_description = group_info.get("description")
        group_owner = group_info.get("owner")
        group_enable = group_info.get("enable")
        group_banner_uri = group_info.get("banner_uri")
        group_icon_uri = group_info.get("icon_uri")
        group_tags = group_info.get("tags")
        group_view_scope = group_info.get("view_scope")

        if group_id not in response:
            response[group_id] = {
                "id": group_id,
                "name": group_name,
                "description": group_description,
                "owner": group_owner,
                "enable": group_enable,
                "banner_uri": group_banner_uri,
                "icon_uri": group_icon_uri,
                "tags": group_tags,
                "view_scope": group_view_scope,
                "roles": [],
            }

        # 添加角色到對應的群組
        role_info = group.get("roles", {})
        response[group_id]["roles"].append(
            {"id": role_info.get("id"), "name": role_info.get("name")}
        )

    # remove group_id == 0

    # 轉換為所需的格式
    formatted_response = [
        {
            "id": group_id,
            "name": data["name"],
            "description": data["description"],
            "owner": data["owner"],
            "enable": data["enable"],
            "banner_uri": data["banner_uri"],
            "icon_uri": data["icon_uri"],
            "tags": data["tags"],
            "view_scope": data["view_scope"],
            "roles": data["roles"],
        }
        for group_id, data in response.items()
    ]

    formatted_response = [group for group in formatted_response]

    # response = {"groups": formatted_response, "count": len(formatted_response)}

    response = {
        "user_info": user,
        "private_courses": user_private_courses,
        "groups_and_roles": formatted_response,
    }

    return response


def get_all_content_view_count_by_date(
    date_start: date, date_end: date, offset: PositiveInt, limit: PositiveInt
):
    """
    Get content view count records from the database for a given date range, with pagination.

    Args:
        date_start: Start date (inclusive)
        date_end: End date (inclusive)
        offset: Number of records to skip (for pagination)
        limit: Maximum number of records to return

    Returns:
        List of content view records from the database

    Raises:
        DatabaseError: If there's an issue querying the database
    """
    try:
        # 獲取實際資料，包含分頁
        content_view_data_db = (
            content_view_mins_db.select("content_id, minutes, date", count="exact")
            .gte("date", date_start.isoformat())  # 大於或等於 date_start
            .lte("date", date_end.isoformat())  # 小於或等於 date_end
            .order("date", desc=True)  # 依日期降序排列
            .limit(limit)
            .offset(offset)
            .execute()
        )
    except Exception as e:
        management_logger.error(
            f"Error fetching content view data from database for range {date_start} to {date_end}: {e}"
        )
        raise general_errors.DatabaseError

    if not content_view_data_db.data:
        management_logger.info(
            f"No content view data found in database for range {date_start} to {date_end}."
        )
        return {"data": [], "count": 0}

    # 返回帶有分頁資訊的結果
    return {"data": content_view_data_db.data, "count": content_view_data_db.count}


def get_course_view_mins_rank(
    date_start: date, date_end: date, limit: PositiveInt, offset: PositiveInt
):
    """
    Get course view mins rank.
    """
    try:
        rank_data = (
            supabase.rpc(
                "get_course_view_rank",
                {
                    "start_date": date_start.isoformat(),
                    "end_date": date_end.isoformat(),
                    "page_limit": limit,
                    "page_offset": offset,
                },
            )
            .execute()
            .data
        )

        count = (
            supabase.rpc(
                "get_course_view_rank_count",
                {
                    "start_date": date_start.isoformat(),
                    "end_date": date_end.isoformat(),
                },
            )
            .execute()
            .data
        )

        return {"data": rank_data, "count": count}
    except Exception as e:
        management_logger.error(f"Error getting course view rank: {e}")
        raise general_errors.DatabaseError


def get_content_view_mins_rank(
    date_start: date, date_end: date, limit: PositiveInt, offset: PositiveInt
):
    """
    Get content view mins rank.
    """
    try:
        rank_data = (
            supabase.rpc(
                "get_content_view_rank",
                {
                    "start_date": date_start.isoformat(),
                    "end_date": date_end.isoformat(),
                    "page_limit": limit,
                    "page_offset": offset,
                },
            )
            .execute()
            .data
        )

        count = (
            supabase.rpc(
                "get_content_view_rank_count",
                {
                    "start_date": date_start.isoformat(),
                    "end_date": date_end.isoformat(),
                },
            )
            .execute()
            .data
        )

        return {"data": rank_data, "count": count}
    except Exception as e:
        management_logger.error(f"Error getting content view rank: {e}")
        raise general_errors.DatabaseError
