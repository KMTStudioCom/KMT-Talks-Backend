from datetime import date
import jwt
from typing import List
from pydantic import PositiveInt
import supabase
import time
import copy
import io

from .schemas import Content_order_update_data
from app.utils.supabase import (
    courses_db,
    contents_db,
    private_courses_viewable_db,
    course_tutors_db,
    tutor_info_db,
    course_tags_db,
    tag_info_db,
    category_info_db,
    category_courses_db,
    user_unlocked_courses_db,
    content_view_mins_db,
    supabase,
)

from app.utils.config import config
from app.utils.cloudflare.stream import get_signed_video_link
from app.utils.logger import logger
from app.utils import errors as general_errors
from app.utils.banner import generate_banner_image
from app.utils.og_banner import create_og_banner

courses_logger = logger.getChild("courses")


def all_courses():
    courses = courses_db.select("*").execute().data
    return courses


def get_group_id_by_course_id(course_id: int):
    try:
        course = courses_db.select("group_id").eq("id", course_id).execute().data
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    if len(course) == 0:
        raise general_errors.CourseNotFoundError

    return course[0]["group_id"]


def get_contents_count_by_course_id(course_id: int):
    try:
        contents = contents_db.select("id").eq("course_id", course_id).execute().data
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    # return the count of contents, which can be 0 if no contents exist
    return len(contents)


def upload_paragraph():
    return False


def get_course_content(course_id: int):
    try:
        content_data = contents_db.select("*").eq("course_id", course_id).execute().data
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    return content_data


def get_content_uri(course_id: int, content_id: int) -> str:
    try:
        contents = (
            contents_db.select("*")
            .eq("course_id", course_id)
            .eq("id", content_id)
            .execute()
            .data
        )
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    if len(contents) == 0:
        raise general_errors.DataNotFoundError

    for content in contents:
        if content["type"] == "video":
            uri_data = get_signed_video_link(content["data"])

    return uri_data


def get_course_view_scope(course_id: int):
    try:
        course = courses_db.select("view_scope").eq("id", course_id).execute().data
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    if len(course) == 0:
        raise general_errors.CourseNotFoundError

    return course[0]["view_scope"]


def verify_user_on_private_course(uid: str, course_id: int):

    user = (
        private_courses_viewable_db.select("*")
        .eq("course_id", course_id)
        .eq("user_id", uid)
        .execute()
        .data
    )
    return len(user) > 0


def get_all_courses_with_offset_and_limit(
    page: PositiveInt,
    items_per_page: PositiveInt,
    category_id: int = None,
    non_enabled_course: bool = False,
):

    _offset = (page - 1) * items_per_page

    # Conditionally adjust the select clause for category_courses join type
    category_related = (
        "category_courses!inner(category_info(*))"
        if category_id
        else "category_courses(category_info(*))"
    )
    select_clause = f"*, tutor_info(*), tag_info(*), {category_related}"

    courses = courses_db.select(
        select_clause,
        count="exact",
    )

    if category_id:
        courses = courses.eq("category_courses.category_id", category_id)

    if non_enabled_course:
        courses = courses.eq("enable", False)
    else:
        # Default to only show enabled courses
        courses = courses.eq("enable", True)

    # Add ordering and pagination
    courses = (
        courses.order("id")
        .order("created_at", desc=True)
        .eq("view_scope", "public")
        .offset(_offset)
        .limit(items_per_page)
    )

    # Execute the query
    courses = courses.execute()

    for course in courses.data:
        course["tutors"] = course.pop("tutor_info")
        course["tags"] = course.pop("tag_info")
        course["category"] = None
        if course.get("category_courses"):
            course["category"] = course.pop("category_courses")[0].get("category_info")

        # Set default banner_uri if None
        if course.get("banner_uri") is None:
            course["banner_uri"] = f"{config.FRONTEND_URL}/course/{course['id']}/og"

    return courses


def get_courses_count(non_enabled_course: bool = False) -> int:
    try:
        query = courses_db.select("*", count="exact")

        if non_enabled_course:
            # Include disabled courses when explicitly requested
            query = query.eq("enable", False)
        else:
            # Default to only count enabled courses
            query = query.eq("enable", True)

        courses = query.limit(0).execute().count
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    return courses


def get_content_by_id(content_id: int):
    try:
        course = contents_db.select("*").eq("id", content_id).execute().data
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    if len(course) == 0:
        raise general_errors.CourseNotFoundError

    return course[0]


def get_course_content_order(course_id: int):
    try:
        course = (
            contents_db.select("id, order").eq("course_id", course_id).execute().data
        )
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    if len(course) == 0:
        raise general_errors.CourseNotFoundError

    return course


def content_order_update_verify(
    course_id: int, update_data: list[Content_order_update_data]
):
    try:
        prev_contents_order = (
            contents_db.select("id, order").eq("course_id", course_id).execute().data
        )
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    if len(prev_contents_order) == 0:
        raise general_errors.CourseNotFoundError

    courses_logger.debug(prev_contents_order)

    # verify if the content_id exists in the course

    for data in update_data:
        # print(data)
        if data.content_id not in [content["id"] for content in prev_contents_order]:
            courses_logger.error("content_id not in the course")
            raise general_errors.UpdateContentDataValidationError

    # verify if the update_data is unique
    content_id_list = []
    for data in update_data:
        content_id_list.append(data.content_id)

    if len(content_id_list) != len(set(content_id_list)):
        courses_logger.error("content_id is not unique")
        raise general_errors.UpdateContentDataValidationError

    updated_contents_order = copy.deepcopy(prev_contents_order)

    for data in update_data:
        # replace contents_order with updated order
        for content in updated_contents_order:
            if content["id"] == data.content_id:
                content["order"] = data.order

    courses_logger.debug(updated_contents_order)

    # check if the updated order is valid
    for content in updated_contents_order:
        if content["order"] < 0:
            courses_logger.error("order is less than 0")
            raise general_errors.UpdateContentDataValidationError
        if content["order"] > len(updated_contents_order):
            courses_logger.error("order is greater than the number of contents")
            raise general_errors.UpdateContentDataValidationError

    # check if the updated order is same as the prev_contents_order
    if prev_contents_order == updated_contents_order:
        courses_logger.error("updated order is the same as prev_contents_order")
        raise general_errors.UpdateContentDataValidationError

    # check if the updated order is unique
    order_list = []

    for content in updated_contents_order:
        order_list.append(content["order"])

    courses_logger.debug(f"order list: {order_list}")

    if len(order_list) != len(set(order_list)):
        courses_logger.error("order is not unique")
        raise general_errors.UpdateContentDataValidationError

    # check if the updated order is continuous
    order_list.sort()
    if len(order_list) != len(set(order_list)):
        courses_logger.error("order is not continuous")
        raise general_errors.UpdateContentDataValidationError

    response = {
        "prev_contents_order": prev_contents_order,
        "updated_contents_order": updated_contents_order,
    }
    return response


def get_video_id_by_content_id(content_id: int):
    try:
        content = contents_db.select("data").eq("id", content_id).execute().data
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    if len(content) == 0:
        raise general_errors.CourseNotFoundError

    return content[0]["data"]


def content_order_change_verify(course_id: int, prev_contents_order: list):
    try:
        contents_order = (
            contents_db.select("id, order")
            .eq("course_id", course_id)
            .order("order")
            .execute()
            .data
        )
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    if len(contents_order) == 0:

        raise general_errors.CourseNotFoundError

    courses_logger.debug(contents_order)

    # check if the contents_order same as the prev_contents_order
    if len(contents_order) != len(prev_contents_order):
        courses_logger.error("contents_order is not the same as prev_contents_order")
        raise general_errors.UpdateContentDataValidationError

    courses_logger.debug(prev_contents_order)
    courses_logger.debug(contents_order)

    return contents_order


def issue_video_upload_token(uploader: str, course_id: int, content_id: int):
    # try:
    #     content = contents_db.select("*").eq("id", content_id).execute().data
    # except Exception as e:
    #     courses_logger.error(e)
    #     raise QueryError

    # if len(content) == 0:
    #     raise CourseNotFoundError

    # if content[0]["type"] != "video":
    #     raise DataNotFoundError

    payload = {
        "uid": uploader,
        "course_id": course_id,
        "content_id": content_id,
        "exp": int(time.time()) + (int(config.JWT_EXPIRE_MINUTES) * 60),
    }

    try:
        token = jwt.encode(
            payload,
            config.JWT_SECRET,
            algorithm="HS256",
        )
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError
    return token


def get_content_status(content_id: int):

    content_data = (
        contents_db.select("data, status, type").eq("id", content_id).execute().data
    )

    if len(content_data) == 0:
        courses_logger.debug(f"Content {content_id} not found in database")
        return ["Not Found"]

    if content_data[0].get("type") == "video":

        if content_data[0].get("data") is None:
            courses_logger.debug(f"Content {content_id} has not initiate upload yet")
            return ["Not Initialized"]

        return [content_data[0].get("status"), content_data[0].get("data")]


def get_course_tags_by_course_id(course_id: int):
    try:
        tags_raw = (
            course_tags_db.select("tag_id, tag_info(*)")
            .eq("course_id", course_id)
            .execute()
            .data
        )

        tags = []

        for tag in tags_raw:
            tags.append(tag["tag_info"])
            tags[-1]["id"] = tag["tag_id"]

    except Exception as e:
        courses_logger.error(f"Failed to get tags for course {course_id}: {str(e)}")
        raise general_errors.DatabaseError

    response = tags
    return response


def get_course_tutors_by_course_id(course_id: int):
    try:
        tutors_raw = (
            course_tutors_db.select("tutor_id, tutor_info(*)")
            .eq("course_id", course_id)
            .execute()
            .data
        )

        tutors = []

        for tutor in tutors_raw:
            tutors.append(tutor["tutor_info"])
            tutors[-1]["id"] = tutor["tutor_id"]

    except Exception as e:
        courses_logger.error(f"Failed to get tutors for course {course_id}: {str(e)}")
        raise general_errors.DatabaseError

    response = tutors
    return response


def update_tutors(course_id: int, tutors: List[PositiveInt]) -> bool:

    # check if all the tutors are exist in tutor_info_db
    try:
        tutor_info = tutor_info_db.select("id").in_("id", tutors).execute().data
    except Exception as e:
        courses_logger.error(f"Failed to get tutor info: {str(e)}")
        raise general_errors.DatabaseError

    if len(tutor_info) != len(tutors):

        courses_logger.error("Tutor not found")
        raise general_errors.TutorNotExistsError

    # get all the existing tutors for the course
    try:
        current_tutors = (
            course_tutors_db.select("tutor_id")
            .eq("course_id", course_id)
            .execute()
            .data
        )
    except Exception as e:
        courses_logger.error(f"Failed to get existing tutors: {str(e)}")
        raise general_errors.DatabaseError

    # for tutors in the input list, check if the tutor is already in the course_tutors_db
    # if not, add the tutor to the course_tutors_db
    # if the tutor is already in the course_tutors_db, skip
    # if the tutor is not in the input list, remove the tutor from the course_tutors_db

    tutors_to_add = []
    tutors_to_remove = []

    for tutor in tutors:
        if tutor not in [t["tutor_id"] for t in current_tutors]:
            tutors_to_add.append({"course_id": course_id, "tutor_id": tutor})

    for tutor in current_tutors:
        if tutor["tutor_id"] not in tutors:
            tutors_to_remove.append(tutor["tutor_id"])

    # print("tutors_to_add: ", tutors_to_add)
    # print("tutors_to_remove: ", tutors_to_remove)

    # update the course_tutors_db
    try:
        if tutors_to_remove:
            course_tutors_db.delete().eq("course_id", course_id).in_(
                "tutor_id", tutors_to_remove
            ).execute()

        if tutors_to_add:
            course_tutors_db.upsert(tutors_to_add).execute()

    except Exception as e:
        courses_logger.error(f"Failed to update tutors: {str(e)}")
        raise general_errors.DatabaseError

    return True


def update_tags(course_id: int, tags: List[PositiveInt]) -> bool:

    # check if all the tags are exist in tag_info_db
    try:
        tag_info = tag_info_db.select("id").in_("id", tags).execute().data
    except Exception as e:
        courses_logger.error(f"Failed to get tag info: {str(e)}")
        raise general_errors.DatabaseError

    if len(tag_info) != len(tags):

        courses_logger.error("Tag not found")
        raise general_errors.TagNotExistsError

    # get all the existing tags for the course
    try:
        current_tags = (
            course_tags_db.select("tag_id").eq("course_id", course_id).execute().data
        )
    except Exception as e:
        courses_logger.error(f"Failed to get existing tags: {str(e)}")
        raise general_errors.DatabaseError

    # for tags in the input list, check if the tag is already in the course_tags_db
    # if not, add the tag to the course_tags_db
    # if the tag is already in the course_tags_db, skip
    # if the tag is not in the input list, remove the tag from the course_tags_db

    tags_to_add = []
    tags_to_remove = []

    for tag in tags:
        if tag not in [t["tag_id"] for t in current_tags]:
            tags_to_add.append({"course_id": course_id, "tag_id": tag})

    for tag in current_tags:
        if tag["tag_id"] not in tags:
            tags_to_remove.append(tag["tag_id"])

    # print("tags_to_add: ", tags_to_add)
    # print("tags_to_remove: ", tags_to_remove)

    # update the course_tags_db
    try:
        if tags_to_remove:
            course_tags_db.delete().eq("course_id", course_id).in_(
                "tag_id", tags_to_remove
            ).execute()

        if tags_to_add:
            course_tags_db.upsert(tags_to_add).execute()

    except Exception as e:
        courses_logger.error(f"Failed to update tags: {str(e)}")
        raise general_errors.DatabaseError

    return True


def update_category(course_id: int, category_id: int) -> bool:

    # check if the category is exist in category_info_db
    try:
        category_info = (
            category_info_db.select("id").eq("id", category_id).execute().data
        )
    except Exception as e:
        courses_logger.error(f"Failed to get category info: {str(e)}")
        raise general_errors.DatabaseError

    try:
        update_response = category_courses_db.upsert(
            [{"course_id": course_id, "category_id": category_id}]
        ).execute()
    except Exception as e:
        courses_logger.error(f"Failed to update category: {str(e)}")
        raise general_errors.DatabaseError

    return True


def get_category_by_course_id(course_id: int):
    try:
        category = (
            category_courses_db.select("category_info(*)")
            .eq("course_id", course_id)
            .execute()
            .data
        )
    except Exception as e:
        courses_logger.error(f"Failed to get category info: {str(e)}")
        raise general_errors.DatabaseError

    # print(category)
    if len(category) == 0:
        return None

    return category[0].get("category_info")


def get_thumbnail_by_content_id(content_id: int):
    try:
        course = courses_db.select("thumbnail_uri").eq("id", content_id).execute().data
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    if len(course) == 0:
        raise general_errors.CourseNotFoundError

    return course[0]["thumbnail_uri"]


def get_thumbnail_data_by_video_uid(video_uid: str):
    try:
        course = (
            contents_db.select("thumbnail_uri, id").eq("data", video_uid).execute().data
        )
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    if len(course) == 0:
        raise general_errors.CourseNotFoundError

    response = {
        "thumbnail_uri": course[0]["thumbnail_uri"],
        "content_id": course[0]["id"],
    }
    return response


def have_course_unlocked(uid: str, course_id: int) -> bool:
    try:
        unlocked_courses = (
            user_unlocked_courses_db.select("course_id")
            .eq("uid", uid)
            .eq("course_id", course_id)
            .execute()
            .data
        )
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.QueryError

    if len(unlocked_courses) == 0:
        raise general_errors.CourseNotUnlockedError

    return True


def get_video_view_mins_by_date(
    content_id: int,
    date_start: date,
    date_end: date,
    offset: PositiveInt = 0,
    limit: PositiveInt = 10,
):
    courses_logger.info(f"content_id: {content_id}")
    try:
        content_view_data_db = (
            content_view_mins_db.select("content_id, minutes, date", count="exact")
            .eq("content_id", content_id)
            .gte("date", date_start.isoformat())  # 大於或等於 date_start
            .lte("date", date_end.isoformat())  # 小於或等於 date_end
            .order("date", desc=True)  # 依日期降序排列
            .limit(limit)
            .offset(offset)
            .execute()
        )
    except Exception as e:
        courses_logger.error(
            f"Error fetching content view data from database for range {date_start} to {date_end}: {e}"
        )
        raise general_errors.DatabaseError

    if not content_view_data_db.data:
        courses_logger.info(
            f"No content view data found in database for range {date_start} to {date_end}."
        )
        return {"data": [], "count": 0}

    # 返回帶有分頁資訊的結果
    return {"data": content_view_data_db.data, "count": content_view_data_db.count}


def legacy_generate_course_banner(course_id: int) -> io.BytesIO:
    """
    Generates a banner for a specific course using the legacy banner generator.
    """
    try:
        course_data = (
            courses_db.select("name").eq("id", course_id).limit(1).execute()
        ).data
        if not course_data:
            raise general_errors.DataNotFoundError("Course not found.")
    except Exception as e:
        courses_logger.error(f"Failed to retrieve course {course_id}: {e}")
        raise general_errors.DatabaseError

    course_name = course_data[0].get("name", "未命名課程")
    text_lines = [course_name]

    tutors = get_course_tutors_by_course_id(course_id)
    if tutors:
        tutor_names = ", ".join([tutor.get("name", "") for tutor in tutors])
        text_lines.append(f"講師: {tutor_names}")

    return generate_banner_image(text_lines)


def generate_course_og_banner(course_id: int) -> io.BytesIO:
    """
    Generates an OG-style banner for a specific course with random colors and logo overlay.
    This mimics the functionality of the TypeScript/React OG banner generator.
    """
    try:
        course_data = (
            courses_db.select("name, description")
            .eq("id", course_id)
            .limit(1)
            .execute()
        ).data
        if not course_data:
            raise general_errors.DataNotFoundError("Course not found.")
    except Exception as e:
        courses_logger.error(f"Failed to retrieve course {course_id}: {e}")
        raise general_errors.DatabaseError

    course_name = course_data[0].get("name", "未命名課程")
    course_description = course_data[0].get("description", "")

    tutors = get_course_tutors_by_course_id(course_id)
    tutor_names = []
    if tutors:
        tutor_names = [tutor.get("name", "") for tutor in tutors]

    # # Get category information
    # try:
    #     category_data = (
    #         courses_db.select("category_courses!inner(category_info!inner(title))")
    #         .eq("id", course_id)
    #         .limit(1)
    #         .execute()
    #     ).data
    #     category_title = "其他"
    #     if category_data and category_data[0].get("category_courses"):
    #         category_info = category_data[0]["category_courses"][0].get("category_info")
    #         if category_info:
    #             category_title = category_info.get("title", "其他")
    # except Exception as e:
    #     courses_logger.warning(f"Failed to retrieve category for course {course_id}: {e}")
    #     category_title = "其他"

    # Import and use the OG banner creator

    # Create subtitle with tutor and category info
    tutor_text = ", ".join(tutor_names) if tutor_names else ""
    subtitle = f"{tutor_text}"

    return create_og_banner(
        title=course_name, subtitle=subtitle, description=course_description
    )


def search_courses_advanced(
    search_query: str,
    page: PositiveInt,
    items_per_page: PositiveInt,
    category_id: int = None,
    search_in_name: bool = True,
    search_in_description: bool = True,
    search_in_tags: bool = True,
    search_in_tutors: bool = True,
    search_in_contents: bool = True,
) -> dict:
    """
    Advanced search for courses across multiple fields.
    
    This function performs a comprehensive search across:
    - Course name
    - Course description
    - Tag names
    - Tutor names
    - Content titles and descriptions
    
    Parameters:
    - search_query: The search string
    - page: Page number for pagination
    - items_per_page: Number of items per page
    - category_id: Optional category filter
    - search_in_name: Whether to search in course names
    - search_in_description: Whether to search in course descriptions
    - search_in_tags: Whether to search in tag names
    - search_in_tutors: Whether to search in tutor names
    - search_in_contents: Whether to search in content titles and descriptions
    
    Returns:
    - A response object with data and count
    """
    
    _offset = (page - 1) * items_per_page
    
    # Build the select clause with joins for tutors and tags
    category_related = (
        "category_courses!inner(category_info(*))"
        if category_id
        else "category_courses(category_info(*))"
    )
    select_clause = f"*, tutor_info(*), tag_info(*), {category_related}"
    
    try:
        # Start building the query
        query = courses_db.select(select_clause, count="exact")
        
        # Build search conditions
        search_conditions = []
        
        # Search in course name and description
        if search_in_name:
            search_conditions.append(f"name.ilike.%{search_query}%")
        if search_in_description:
            search_conditions.append(f"description.ilike.%{search_query}%")
        
        # For tags and tutors, we need to use the joined tables
        # Since PostgREST doesn't support searching in joined tables directly via .or_(),
        # we'll need to either:
        # 1. Do multiple queries and merge results (complex, may have duplicates)
        # 2. Use a database function/view (recommended for production)
        # 3. Filter in Python after fetching (simple but less efficient)
        
        # Apply basic filters first
        query = query.eq("enable", True).eq("view_scope", "public")
        
        # Apply category filter if provided
        if category_id:
            query = query.eq("category_courses.category_id", category_id)
        
        # Apply course name/description search if applicable
        if search_conditions:
            query = query.or_(",".join(search_conditions))
        
        # If we're only searching tags/tutors/contents (not name/description), 
        # we need to fetch more results to filter in Python
        # Otherwise, fetch normally
        fetch_limit = items_per_page
        if not search_conditions and (search_in_tags or search_in_tutors or search_in_contents):
            # Fetch more to account for Python filtering
            fetch_limit = items_per_page * 5  # Adjust multiplier as needed
        
        # Execute the query
        response = query.order("id").offset(_offset).limit(fetch_limit).execute()
        
        # Post-process results
        matched_courses = []
        query_lower = search_query.lower()
        
        for course in response.data:
            # Transform the response structure
            course["tutors"] = course.pop("tutor_info", [])
            course["tags"] = course.pop("tag_info", [])
            course["category"] = None
            if course.get("category_courses"):
                category_courses = course.pop("category_courses")
                if category_courses and len(category_courses) > 0:
                    course["category"] = category_courses[0].get("category_info")
            
            # Check if search query matches any of the enabled search fields
            match_found = False
            
            # Check course name
            if search_in_name and not match_found:
                course_name = course.get("name", "").lower()
                if query_lower in course_name:
                    match_found = True
            
            # Check course description
            if search_in_description and not match_found:
                course_desc = course.get("description", "").lower()
                if query_lower in course_desc:
                    match_found = True
            
            # Check tags
            if search_in_tags and not match_found:
                tags = course.get("tags", [])
                for tag in tags:
                    tag_name = tag.get("name", "").lower()
                    if query_lower in tag_name:
                        match_found = True
                        break
            
            # Check tutors
            if search_in_tutors and not match_found:
                tutors = course.get("tutors", [])
                for tutor in tutors:
                    tutor_name = tutor.get("name", "").lower()
                    if query_lower in tutor_name:
                        match_found = True
                        break
            
            # Check contents (titles and descriptions)
            if search_in_contents and not match_found:
                try:
                    course_id = course.get("id")
                    contents = contents_db.select("title, description").eq("course_id", course_id).execute().data
                    
                    for content in contents:
                        content_title = content.get("title", "").lower()
                        content_desc = content.get("description", "").lower() if content.get("description") else ""
                        
                        if query_lower in content_title or query_lower in content_desc:
                            match_found = True
                            break
                except Exception as e:
                    courses_logger.warning(f"Failed to search contents for course {course_id}: {e}")
            
            # Include course if we found a match
            if match_found:
                # Set default banner_uri if None
                if course.get("banner_uri") is None:
                    course["banner_uri"] = f"{config.FRONTEND_URL}/course/{course['id']}/og"
                matched_courses.append(course)
                
                # Stop if we have enough results
                if len(matched_courses) >= items_per_page:
                    break
        
        # Create response object with matched courses
        # Note: The count is approximate when filtering by tags/tutors/contents in Python
        result = type('obj', (object,), {
            'data': matched_courses[:items_per_page],  # Ensure we don't return more than requested
            'count': len(matched_courses) if (search_in_tags or search_in_tutors or search_in_contents) else response.count
        })()
        
        return result
        
    except Exception as e:
        courses_logger.error(f"Error in advanced search: {e}")
        raise general_errors.DatabaseError
