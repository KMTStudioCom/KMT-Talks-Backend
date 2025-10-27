from datetime import datetime, timedelta
from typing import Literal
from fastapi import APIRouter, Depends
from pydantic import PositiveInt
import json
from datetime import date

from app.utils.access.schemas import User_Data

from .schemas import (
    Landing_page_data,
    Landing_page_payload_data,
    LandingPageResponse,
    LandingPageUpdateResponse,
    LandingPageHistoryResponse,
    PermissionResponse,
    PermissionDetailResponse,
)
from .services import (
    get_course_by_id_list,
    get_course_by_id,
    get_latest_courses,
    get_random_courses,
    get_truly_random_courses,
    get_popular_courses,
    get_suggested_courses,
    process_landing_page_blocks,
    get_all_content_view_count_by_date,
    get_course_view_mins_rank as get_course_view_mins_rank_service,
    get_content_view_mins_rank as get_content_view_mins_rank_service,
)

from app.utils.logger import logger
from app.utils.access import verify_token, Token_Data, verify_permission
from app.utils.activity.course import recored_content_view
from app.utils import errors as general_errors
from app.utils.supabase import landing_page_db, content_view_mins_db, contents_db
from app.utils.cloudflare.analytics import get_all_content_view_mins

router = APIRouter()
management_logger = logger.getChild("management")


@router.post("/landing_page", tags=["management", "admin"])
async def update_landing_page(
    payload: dict,
    token_payload: User_Data = Depends(verify_token),
) -> LandingPageUpdateResponse:
    """
    Updates or creates the landing page configuration.

    Functionality:
    - Sets the provided payload as the new active landing page data.
    - Disables any previously active landing page configurations.
    - Requires admin privileges to perform the update.

    Parameters:
    - payload: A dictionary containing the new landing page structure, expected under a "data" key.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`UPDATE_LANDING_PAGE`). The payload is not validated and should be correctly structured by the client.

    Returns:
    - A `LandingPageUpdateResponse` object with the newly created and enabled landing page record.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `InvalidDataError` if the payload is missing.
    - Raises `DatabaseError` if database operations fail.
    """

    # Check if the user has permission to update landing page
    if not verify_permission(token_payload.uid, 0, "UPDATE_LANDING_PAGE"):
        raise general_errors.PermissionDeniedError

    if payload is None:
        raise general_errors.InvalidDataError

    # print(payload)

    insert_data = {"data": payload, "enable": "true"}

    # get old enable landing page
    old_enable_landing_page = (
        landing_page_db.select("*").eq("enable", "true").execute().data
    )
    # set old landing page's enable to false
    if old_enable_landing_page:
        for old in old_enable_landing_page:
            old["enable"] = "false"
            try:
                landing_page_db.update(old).eq("id", old["id"]).execute()
            except Exception as e:
                management_logger.error(e)
                raise general_errors.DatabaseError

    # insert new landing page data
    try:
        db_response = landing_page_db.insert(insert_data).execute().data[0]
    except Exception as e:
        management_logger.error(e)
        raise general_errors.DatabaseError

    return db_response


@router.get("/landing_page", tags=["management", "user"])
async def get_enable_landing_page():
    """
    Retrieves and processes the currently enabled landing page configuration.

    Functionality:
    - Fetches the active landing page data from the database.
    - Parses the data blocks (e.g., 'manual', 'latest', 'popular') and populates them with corresponding course data.
    - Uses optimized batch processing to minimize database queries.

    Parameters:
    - None

    Usage:
    This is a public endpoint for clients to get the structure and content of the landing page.

    Returns:
    - A list of processed landing page blocks, with course lists populated.

    Error handling:
    - Raises `DatabaseError` if fetching landing page or course data fails.
    """

    try:
        landing_page_json = (
            landing_page_db.select("*").eq("enable", "true").execute().data
        )
    except Exception as e:
        management_logger.error(e)
        raise general_errors.DatabaseError

    if not landing_page_json:
        return []

    landing_page_data = landing_page_json[0]["data"]

    # Check if the data contains a "data" key (old format) or is the blocks directly (new format)
    if isinstance(landing_page_data, dict) and "data" in landing_page_data:
        landing_page_blocks = landing_page_data["data"]
    else:
        landing_page_blocks = landing_page_data

    management_logger.info(f"Processing {len(landing_page_blocks)} landing page blocks")

    # Use optimized batch processing function
    response = process_landing_page_blocks(landing_page_blocks)

    return response


@router.get(
    "/landing_page/history",
    response_model=LandingPageHistoryResponse,
    tags=["management", "admin"],
)
async def get_all_landing_page(
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves a paginated history of all landing page configurations.

    Functionality:
    - Fetches all landing page records from the database, sorted by creation date.
    - Supports pagination.

    Parameters:
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`UPDATE_LANDING_PAGE`).

    Returns:
    - A `LandingPageHistoryResponse` object containing a list of landing page records and a total count.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if the database query fails.
    """

    # Check if the user has permission to update landing page
    # in order to get all landing page, the user must have permission to update landing page
    if not verify_permission(token_payload.uid, 0, "UPDATE_LANDING_PAGE"):
        raise general_errors.PermissionDeniedError

    _offset = (page - 1) * items_per_page

    try:
        db_response_data = (
            landing_page_db.select("*")
            .order("created_at", desc=True)
            .limit(items_per_page)
            .offset(_offset)
            .execute()
            .data
        )

    except Exception as e:
        management_logger.error(e)
        raise general_errors.DatabaseError

    return db_response_data


@router.get("/landing_page/version/{version_id}", tags=["management", "admin"])
async def get_pervious_landing_page(
    version_id: PositiveInt | Literal["latest"] | Literal["enable"],
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves a specific version of the landing page configuration.

    Functionality:
    - Fetches a landing page record by its version ID.
    - Supports special keywords 'latest' (for the most recently created) and 'enable' (for the currently active one).

    Parameters:
    - version_id: The ID of the version to retrieve, or 'latest' or 'enable'.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`UPDATE_LANDING_PAGE`).

    Returns:
    - A dictionary with the landing page data, or `None` if not found.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if the database query fails.
    """

    # Check if the user has permission to update landing page
    # in order to get all landing page, the user must have permission to update landing page
    if not verify_permission(token_payload.uid, 0, "UPDATE_LANDING_PAGE"):
        raise general_errors.PermissionDeniedError

    if version_id == "latest":
        try:
            db_response = (
                landing_page_db.select("*")
                .order("created_at", desc=True)
                .limit(1)
                .execute()
            )
            if not db_response.data:
                return None  # 或者可以返回空字典 {}，取決於你的使用場景
            db_response_data = db_response.data[0]
        except Exception as e:
            management_logger.error(e)
            raise general_errors.DatabaseError

        response = db_response_data.get("data")

        return response

    if version_id == "enable":
        try:
            db_response = landing_page_db.select("*").eq("enable", "true").execute()
            if not db_response.data:
                return None
            db_response_data = db_response.data[0]
        except Exception as e:
            management_logger.error(e)
            raise general_errors.DatabaseError

        response = db_response_data.get("data")

        return response

    try:
        db_response = landing_page_db.select("*").eq("id", version_id).execute()
        if not db_response.data:
            return None
        db_response_data = db_response.data[0]
    except Exception as e:
        management_logger.error(e)
        raise general_errors.DatabaseError

    response = db_response_data.get("data")

    return response


@router.post("/landing_page/{version_id}/enable", tags=["management", "admin"])
async def enable_landing_page(
    version_id: PositiveInt,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Enables a specific version of the landing page, making it the active one.

    Functionality:
    - Sets the 'enable' flag to `True` for the specified landing page version.
    - Disables all other landing page versions.

    Parameters:
    - version_id: The ID of the landing page version to enable.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`UPDATE_LANDING_PAGE`).

    Returns:
    - A dictionary with the data of the newly enabled landing page.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if database operations fail.
    """

    # Check if the user has permission to update landing page
    # in order to get all landing page, the user must have permission to update landing page
    if not verify_permission(token_payload.uid, 0, "UPDATE_LANDING_PAGE"):
        raise general_errors.PermissionDeniedError

    # get old enable landing page
    old_enable_landing_page = (
        landing_page_db.select("*").eq("enable", "true").execute().data
    )
    # set old landing page's enable to false
    if old_enable_landing_page:
        for old in old_enable_landing_page:
            old["enable"] = "false"
            try:
                landing_page_db.update(old).eq("id", old["id"]).execute()
            except Exception as e:
                management_logger.error(e)
                raise general_errors.DatabaseError

    # set new landing page's enable to true
    try:
        db_response_data = (
            landing_page_db.update({"enable": "true"})
            .eq("id", version_id)
            .execute()
            .data[0]
        )
    except Exception as e:
        management_logger.error(e)
        raise general_errors.DatabaseError

    response = db_response_data.get("data")

    return response


@router.get(
    "/permission/all", response_model=PermissionResponse, tags=["management", "admin"]
)
async def get_all_permissions() -> PermissionResponse:
    """
    Retrieves a list of all available permissions in the system. (Placeholder)

    Functionality:
    - This is a placeholder endpoint for future implementation.

    Returns:
    - Empty permission list as a placeholder.
    """

    return PermissionResponse(data=[])


@router.get(
    "/permission/{permission_payload}",
    response_model=PermissionDetailResponse,
    tags=["management", "admin"],
)
async def get_permission_by_id(
    permission_payload: PositiveInt,
) -> PermissionDetailResponse:
    """
    Retrieves details for a specific permission by its ID. (Placeholder)

    Functionality:
    - This is a placeholder endpoint for future implementation.

    Parameters:
    - permission_payload: The ID of the permission.

    Returns:
    - Placeholder permission detail with the provided ID.
    """

    return PermissionDetailResponse(
        id=permission_payload,
        name="PLACEHOLDER_PERMISSION",
        description="This is a placeholder permission for future implementation.",
    )


@router.post("/update_yesterday_content_view_count", tags=["management", "admin"])
async def update_yesterday_content_view_count():
    """
    Updates the content view minutes table with data from the previous day from Cloudflare Analytics.

    Functionality:
    - Fetches video view data from Cloudflare for the previous day.
    - Maps Cloudflare video UIDs to internal content IDs.
    - Upserts the aggregated view minutes into the `content_view_mins` table.

    Parameters:
    - None

    Usage:
    This is an administrative endpoint, likely called by a scheduled job, to keep analytics data synchronized.

    Returns:
    - A list of the upserted records for the previous day, or an error dictionary on failure.

    Error handling:
    - Logs warnings for videos found in Cloudflare but not in the local `contents` table.
    - Logs errors for database or Cloudflare API failures.
    """
    yesterday_dt = datetime.now() - timedelta(days=1)
    yesterday_str = yesterday_dt.strftime("%Y-%m-%d")
    today_str = datetime.now().strftime("%Y-%m-%d")  # For Cloudflare query end date

    # test data
    # yesterday_dt = date(2025, 4, 15)
    # today_str = date(2025, 5, 16)
    # yesterday_str = yesterday_dt.strftime("%Y-%m-%d")

    # Call get_all_content_view_mins with a date range from yesterday to today
    # The function's GraphQL query uses date_lt (less than) for end_date, so today_str
    # will get all data up to but not including today
    content_view_data_from_cf = get_all_content_view_mins(
        start_date=yesterday_dt, end_date=today_str
    )

    if not content_view_data_from_cf:
        management_logger.info(
            "No content view data retrieved from Cloudflare for yesterday."
        )
        return []

    # 新的記錄格式包含 "date", "uid", "minutesViewed" 欄位
    data_to_insert = []
    skipped_due_to_missing_content = 0

    # skip 篩選只有昨天的資料 (檢查 date 欄位)
    # yesterdays_content_view_data = [item for item in content_view_data_from_cf if item.get("date") == yesterday_str]
    # management_logger.info(f"Filtered {len(yesterdays_content_view_data)} records for yesterday ({yesterday_str}) from {len(content_view_data_from_cf)} total records.")

    # management_logger.info(f"Yesterdays content view data: {yesterdays_content_view_data}")

    for content_cf in content_view_data_from_cf:
        video_uid = content_cf.get("uid")
        minutes_viewed = content_cf.get("minutesViewed")
        record_date = content_cf.get("date")

        if not video_uid:
            management_logger.warning(
                f"Skipping entry due to missing video_uid from Cloudflare: {content_cf}"
            )
            continue

        # 1. Check if video_id exists in the 'contents' table and get content_id
        try:
            content_check_response = (
                contents_db.select("id").eq("data", video_uid).limit(1).execute()
            )

            if not content_check_response.data:
                management_logger.warning(
                    f"Video with uid {video_uid} not found in 'contents' table. Skipping insert into 'content_view_mins'."
                )
                skipped_due_to_missing_content += 1
                continue

            content_id = content_check_response.data[0]["id"]

        except Exception as e:
            management_logger.error(
                f"Error checking 'contents' table for video_uid {video_uid}: {e}"
            )
            continue  # Skip this record on error

        data_to_insert.append(
            {
                "content_id": content_id,
                "minutes": minutes_viewed,
                "date": record_date,
            }
        )

    if data_to_insert:
        try:
            response = content_view_mins_db.upsert(
                data_to_insert,
                on_conflict="content_id,date",
            ).execute()

            if hasattr(response, "error") and response.error:
                management_logger.error(
                    f"Error during batch upsert to content_view_mins: {response.error}"
                )

            management_logger.info(
                f"Attempted to upsert {len(data_to_insert)} records into 'content_view_mins'."
            )

        except Exception as e:
            management_logger.error(
                f"Database error during batch upsert to content_view_mins: {e}"
            )

    management_logger.info(
        f"Update yesterday content view count summary: Skipped (missing content): {skipped_due_to_missing_content}, Processed for upsert: {len(data_to_insert)}"
    )

    try:
        yesterday_data = (
            content_view_mins_db.select("*").eq("date", yesterday_str).execute().data
        )
    except Exception as e:
        management_logger.error(f"Failed to fetch yesterday's data after update: {e}")
        return {"error": "Failed to fetch data after update.", "details": str(e)}

    return yesterday_data


@router.get(
    "/stats/get_all_content_view_count_by_date_period", tags=["management", "admin"]
)
async def get_all_content_view_count_by_date_period(
    date_start: date,
    date_end: date,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves paginated content view counts from the database for a specified date range.

    Functionality:
    - Fetches aggregated content view data between a start and end date.
    - Supports pagination.

    Parameters:
    - date_start: The start date of the query range (inclusive).
    - date_end: The end date of the query range (inclusive).
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`GET_CONTENT_VIEW_COUNT_BY_DATE_PERIOD`).

    Returns:
    - A dictionary containing a list of content view records and a total count, or an error dictionary on failure.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Returns an error dictionary if the database query fails.
    """

    if not verify_permission(
        token_payload.uid, 0, "GET_CONTENT_VIEW_COUNT_BY_DATE_PERIOD"
    ):
        raise general_errors.PermissionDeniedError

    try:
        _offset = (page - 1) * items_per_page
        content_view_result = get_all_content_view_count_by_date(
            date_start=date_start,
            date_end=date_end,
            offset=_offset,
            limit=items_per_page,
        )

        if content_view_result.get("data"):
            for item in content_view_result["data"]:
                if isinstance(item.get("date"), date):
                    item["date"] = item["date"].isoformat()

        return content_view_result
    except Exception as e:
        management_logger.error(f"Error in get_content_view_count_by_date_period: {e}")
        return {"error": "Failed to retrieve content view data.", "details": str(e)}


@router.get("/stats/course_view_mins_rank", tags=["management", "admin"])
async def get_course_view_mins_rank(
    date_start: date,
    date_end: date,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves a ranked list of courses based on total view minutes within a date range.

    Functionality:
    - Calls a database function (`get_course_view_rank`) to calculate and rank courses by view time.
    - Supports pagination.

    Parameters:
    - date_start: The start date of the query range.
    - date_end: The end date of the query range.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`GET_COURSE_VIEW_MIN_RANK`).

    Returns:
    - A paginated list of ranked courses with their total view minutes.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if the database function call fails.
    """
    if not verify_permission(token_payload.uid, 0, "GET_COURSE_VIEW_MIN_RANK"):
        raise general_errors.PermissionDeniedError

    _offset = (page - 1) * items_per_page

    try:
        result = get_course_view_mins_rank_service(
            date_start=date_start,
            date_end=date_end,
            limit=items_per_page,
            offset=_offset,
        )
        return result
    except Exception as e:
        management_logger.error(f"Error in get_course_view_mins_rank: {e}")
        raise general_errors.DatabaseError


@router.get("/stats/content_view_mins_rank", tags=["management", "admin"])
async def get_content_view_mins_rank(
    date_start: date,
    date_end: date,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves a ranked list of content items based on total view minutes within a date range.

    Functionality:
    - Calls a database function (`get_content_view_rank`) to calculate and rank content by view time.
    - Supports pagination.

    Parameters:
    - date_start: The start date of the query range.
    - date_end: The end date of the query range.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page (default: 10).
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`GET_CONTENT_VIEW_MIN_RANK`).

    Returns:
    - A paginated list of ranked content items with their total view minutes.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if the database function call fails.
    """
    if not verify_permission(token_payload.uid, 0, "GET_CONTENT_VIEW_MIN_RANK"):
        raise general_errors.PermissionDeniedError

    _offset = (page - 1) * items_per_page

    try:
        result = get_content_view_mins_rank_service(
            date_start=date_start,
            date_end=date_end,
            limit=items_per_page,
            offset=_offset,
        )
        return result
    except Exception as e:
        management_logger.error(f"Error in get_content_view_mins_rank: {e}")
        raise general_errors.DatabaseError


# @router.get("/get_view_count_by_date_period/{content_id}", tags=["management", "admin"])
# async def get_view_count_by_date_period(
#     content_id: str,
#     date_start: date,
#     date_end: date,
#     page: PositiveInt = 1,
#     items_per_page: PositiveInt = 10
#     ):
#     """
#     Get view count by date period for a specific content.
#     """
#     try:
#         _offset = (page - 1) * items_per_page
#         content_view_result = get_content_view_count_by_date(
#             date_start=date_start,
#             date_end=date_end,
#             offset=_offset,
#             limit=items_per_page
#         )

#         if content_view_result.get("data"):
#             for item in content_view_result["data"]:
#                 if isinstance(item.get("date"), date):
#                     item["date"] = item["date"].isoformat()

#         return content_view_result
#     except Exception as e:
#         management_logger.error(f"Error in get_view_count_by_date_period: {e}")
#         return {"error": "Failed to retrieve content view data.", "details": str(e)}
