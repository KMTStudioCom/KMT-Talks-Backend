from fastapi import APIRouter, Depends
from pydantic import PositiveInt
from typing import Optional

from app.utils.access.schemas import User_Data
from app.utils.logger import logger
from app.utils.access import verify_token, Token_Data
from app.utils.activity.course import recored_content_view, get_user_content_status
from app.utils import errors as general_errors
from app.utils.config import config

from .schemas import (
    Course_status_data,
    Update_content_view_record_data,
    Content_status_data,
)
from .services import (
    get_user_course_view_logs_by_uid,
    get_user_course_view_logs_by_course_id,
    get_user_content_view_logs,
    get_user_started_course_view_logs_by_uid,
)

router = APIRouter()
activity_logger = logger.getChild("activity")


@router.post("/content_view")
async def update_content_view_record(
    update_content_view_record_data: Update_content_view_record_data,
    token_payload: User_Data = Depends(verify_token),
) -> Content_status_data:
    """
    Records a user's content view activity.

    Functionality:
    - Updates the viewing history for a piece of content.
    - Tracks watched seconds and total watched time.
    - Retrieves and returns the current viewing status of the content.

    Parameters:
    - update_content_view_record_data: Data object containing:
      * content_id: The ID of the content being viewed.
      * course_id: The ID of the course the content belongs to.
      * last_watched_second: The timestamp of the last watched second.
      * add_total_watched_second: The number of seconds to add to the total watch time.
    - token_payload: The authenticated user's data.

    Usage:
    Requires a valid user authentication token. Called periodically by the client to log viewing progress.

    Returns:
    - A `Content_status_data` object with the updated viewing status, including completion status and watch times.

    Error handling:
    - Raises `InvalidToken` if the authentication token is invalid.
    - Raises `DataNotFoundError` if the specified content or course is not found.
    - Raises `DatabaseError` for database-related issues.
    """

    recored_content_view(
        uid=token_payload.uid,
        content_id=update_content_view_record_data.content_id,
        course_id=update_content_view_record_data.course_id,
        add_total_watched_second=update_content_view_record_data.add_total_watched_second,
        watched_second=update_content_view_record_data.last_watched_second,
    )

    content_view_status = get_user_content_status(
        uid=token_payload.uid, content_id=update_content_view_record_data.content_id
    )

    return content_view_status


@router.get("/course/{course_id}", tags=["user"])
def get_course_view_history(
    course_id: int,
    token_payload: User_Data = Depends(verify_token),
) -> Course_status_data:
    """
    Retrieves the viewing history for a specific course for the authenticated user.

    Functionality:
    - Fetches the user's viewing logs for a given course.
    - Gathers details about the course, such as name, description, and banner.
    - Segregates the content within the course into 'finished' and 'on-going' lists.

    Parameters:
    - course_id: The ID of the course to retrieve history for.
    - token_payload: The authenticated user's data.

    Usage:
    Requires a valid user authentication token. Used to display a user's progress within a course.

    Returns:
    - A `Course_status_data` object containing detailed course and content viewing history.

    Error handling:
    - Raises `DatabaseError` if there is an issue querying the database.
    """

    # get course view history from user_course_view_logs_db by course_id and uid
    user_course_view_logs = get_user_course_view_logs_by_course_id(
        uid=token_payload.uid, course_id=course_id
    )

    response = {
        "course_id": course_id,
        "completed": False,
        "completed_at": None,
        "last_view_at": None,
        "first_view_at": None,
        "name": None,
        "description": None,
        "banner_uri": None,
        "tutor": None,
        "finished_content": [],
        "on_going_content": [],
    }

    if user_course_view_logs == []:
        return response

    response["completed"] = user_course_view_logs[0]["completed"]
    response["completed_at"] = user_course_view_logs[0]["completed_at"]
    response["last_view_at"] = user_course_view_logs[0]["last_view_at"]
    response["first_view_at"] = user_course_view_logs[0]["first_view_at"]
    response["name"] = user_course_view_logs[0]["courses"]["name"]
    response["description"] = user_course_view_logs[0]["courses"]["description"]
    response["banner_uri"] = user_course_view_logs[0]["courses"]["banner_uri"]
    response["tutor"] = None  # Set to None since tutor column doesn't exist

    # Set default banner_uri if None
    if response["banner_uri"] is None:
        response["banner_uri"] = f"{config.FRONTEND_URL}/course/{course_id}/og"

    # get course view history from user_content_view_logs_db by course_id and uid
    user_content_view_logs = get_user_content_view_logs(
        uid=token_payload.uid, course_id=course_id
    )

    if user_content_view_logs == []:
        return response

    for content in user_content_view_logs:
        if content["completed"] == True:
            response["finished_content"].append(content)
        else:
            response["on_going_content"].append(content)

    return response


@router.get("/history", tags=["user"])
def get_recent_viewed_started_course(
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    all: Optional[bool] = False,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves a paginated list of courses that the user has started but not yet completed.

    Functionality:
    - Fetches courses that are currently in progress for the authenticated user.
    - Provides pagination to handle a large number of courses.
    - Database operations automatically include retry functionality.
    - If `all` is False, only enabled courses are returned.
    - If `all` is True, also include disabled (下架) courses, which are marked as "已下架課程".

    Parameters:
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - all: Whether to include disabled courses (default: False).
    - token_payload: The authenticated user's data.

    Usage:
    Requires a valid user authentication token. Used to display a "Continue Watching" or "My Courses" section.

    Returns:
    - A list of `Course_status_data` objects for each in-progress course.

    Error handling:
    - Raises `DatabaseError` if there is an issue querying the database.
    - Database operations are automatically retried on transient failures.
    """

    response = get_user_started_course_view_logs_by_uid(
        uid=token_payload.uid, page=page, items_per_page=items_per_page, all=all
    )
    return response
