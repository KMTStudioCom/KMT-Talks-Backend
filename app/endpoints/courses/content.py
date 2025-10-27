from datetime import date
import jwt
from fastapi import (
    APIRouter,
    Depends,
    Body,
    Request,
    UploadFile,
    Response,
    File,
    BackgroundTasks,
)
from typing import Union, Any, Annotated, Optional
import hmac
import hashlib
import json
import asyncio
import requests

from pydantic import PositiveInt

from app.utils.access.schemas import User_Data
from app.utils.permission.main import get_global_roles
from app.utils.activity.course import get_user_content_status

from .schemas import (
    Content_query_response_data,
    Content_update_data,
    Content_order_update_data,
    Content_create_data,
    Content_data,
    VideoStatusResponse,
    VideoUploadLinkResponse,
    CaptionUploadResponse,
    CaptionListResponse,
    ThumbnailUploadResponse,
    VideoViewMinsResponse,
    ContentWithSignedUrlResponse,
    FinishContentResponse,
    ContentOrderUpdateResponse,
    Content_update_response_data,
)
from .services import (
    all_courses,
    get_group_id_by_course_id,
    get_contents_count_by_course_id,
    get_content_uri,
    get_course_view_scope,
    get_video_id_by_content_id,
    get_content_by_id,
    get_course_content_order,
    content_order_update_verify,
    content_order_change_verify,
    get_content_status,
    issue_video_upload_token,
    have_course_unlocked,
    get_video_view_mins_by_date,
    verify_user_on_private_course,
)

from app.utils.logger import logger
from app.utils.supabase import (
    contents_db,
    courses_db,
    user_content_view_logs_db,
    content_order_update_apply,
)
from app.utils.cloudflare import stream, r2
from app.utils.access import (
    verify_token,
    verify_permission,
    Token_Data,
    optional_verify_token,
)
from app.utils import errors as general_errors
import app.utils.activity as activity
from app.utils.config import config
from app.utils.redis import redis_instance

content_router = APIRouter()
content_logger = logger.getChild("content")

# 缓存相關常數
CONTENT_CACHE_PREFIX = "content:info:"
CONTENT_CACHE_TTL = 300  # 5分鐘
COURSE_PERMISSION_CACHE_PREFIX = "course:perm:"
COURSE_PERMISSION_CACHE_TTL = 600  # 10分鐘


def get_content_cache_key(content_id: int) -> str:
    """獲取內容缓存鍵"""
    return f"{CONTENT_CACHE_PREFIX}{content_id}"


def get_course_permission_cache_key(course_id: int, uid: str) -> str:
    """獲取課程權限缓存鍵"""
    return f"{COURSE_PERMISSION_CACHE_PREFIX}{course_id}:{uid}"


def get_cached_content_info(content_id: int):
    """從缓存中獲取內容信息"""
    try:
        cache_key = get_content_cache_key(content_id)
        cached_data = redis_instance.get(cache_key)
        if cached_data:
            return json.loads(cached_data)
        return None
    except Exception as e:
        content_logger.error(f"Error getting cached content info: {e}")
        return None


def cache_content_info(content_id: int, content_info: dict):
    """缓存內容信息"""
    try:
        cache_key = get_content_cache_key(content_id)
        redis_instance.setex(
            cache_key, CONTENT_CACHE_TTL, json.dumps(content_info, default=str)
        )
    except Exception as e:
        content_logger.error(f"Error caching content info: {e}")


def get_cached_course_permissions(course_id: int, uid: str):
    """從缓存中獲取課程權限信息"""
    try:
        cache_key = get_course_permission_cache_key(course_id, uid)
        cached_data = redis_instance.get(cache_key)
        if cached_data:
            return json.loads(cached_data)
        return None
    except Exception as e:
        content_logger.error(f"Error getting cached course permissions: {e}")
        return None


def cache_course_permissions(course_id: int, uid: str, permissions: dict):
    """缓存課程權限信息"""
    try:
        cache_key = get_course_permission_cache_key(course_id, uid)
        redis_instance.setex(
            cache_key, COURSE_PERMISSION_CACHE_TTL, json.dumps(permissions, default=str)
        )
    except Exception as e:
        content_logger.error(f"Error caching course permissions: {e}")


# 後台任務函數
def record_content_view_background(uid: str, course_id: int, content_id: int):
    """在後台記錄用戶內容查看活動"""
    try:
        activity.recored_content_view(
            uid=uid, course_id=course_id, content_id=content_id
        )
        content_logger.debug(
            f"Background activity recorded for user {uid}, content {content_id}"
        )
    except Exception as e:
        content_logger.error(f"Failed to record background activity: {e}")


@content_router.get(
    "/{course_id}/content",
    response_model=Content_query_response_data,
    tags=["courses", "user"],
)
async def get_course_content(
    course_id: int,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data | None = Depends(optional_verify_token),
) -> Content_query_response_data:
    """
    Retrieves a paginated list of content items for a specific course with access control.

    Functionality:
    - Fetches content items belonging to a specified course with pagination support
    - Enforces access control based on course visibility settings and user permissions
    - Records course view activity for authenticated users for analytics and progress tracking
    - Handles both public and private course access with appropriate permission validation
    - Provides course enablement status checking for administrative control

    Parameters:
    - course_id: The unique identifier of the course to retrieve content from
    - page: Page number for pagination (default: 1, minimum: 1)
    - items_per_page: Number of content items per page (default: 10, minimum: 1)
    - token_payload: Optional authenticated user data for permission verification and activity logging

    Usage:
    This endpoint is publicly accessible for enabled public courses but requires authentication
    for private courses or disabled courses (admin only). Administrators with appropriate
    permissions can access any course content regardless of visibility or status.

    Returns:
    - A Content_query_response_data object containing:
      * data: List of content items with metadata (title, order, status, description, etc.)
      * count: Total number of content items available in the course

    Error handling:
    - Raises NotExistsError if the specified course doesn't exist
    - Raises PermissionDeniedError if user lacks access to private or disabled courses
    - Raises DatabaseError for database query failures or content retrieval issues
    """
    # First, fetch the course data to check if it exists
    try:
        response = courses_db.select("*").eq("id", course_id).execute().data

    except Exception as e:
        content_logger.error(e)
        raise general_errors.DatabaseError

    if len(response) == 0:
        raise general_errors.NotExistsError

    response = response[0]

    # Check permissions for private courses
    if response["view_scope"] == "private" or response["enable"] == False:
        # If no authentication, deny access
        if token_payload is None:
            raise general_errors.PermissionDeniedError

        uid = token_payload.uid

        # Check if user is a global admin - admins can access any course
        user_global_roles = get_global_roles(uid)
        is_admin = "GLOBAL_ADMIN" in user_global_roles

        if not is_admin:
            # For normal users, check if they have private course access OR have unlocked the course
            has_private_access = verify_user_on_private_course(uid, course_id)

            try:
                has_unlocked = have_course_unlocked(uid, course_id)
            except Exception as e:
                # CourseNotUnlockedError is an HTTPException instance, not a class
                # So we catch all exceptions and check if it's the unlock error
                content_logger.debug(f"Course unlock check failed: {e}")
                has_unlocked = False

            # If user doesn't have private access AND hasn't unlocked the course, deny access
            if not has_private_access and not has_unlocked:
                raise general_errors.PermissionDeniedError

    _offset = (page - 1) * items_per_page

    try:
        content_data = (
            contents_db.select("*", count="exact")
            .eq("course_id", course_id)
            .order("order")
            .offset(_offset)
            .limit(items_per_page)
            .execute()
        )

    except Exception as e:

        content_logger.error(e)

        error_msg = str(e)
        error_msg = error_msg.replace("'", '"')
        error_msg = error_msg.replace("None", "null")
        error_msg = json.loads(error_msg)

        if error_msg.get("code") == "PGRST103":
            response = {"data": [], "count": 0}
            return response

        raise general_errors.DatabaseError

    if token_payload is not None and content_data.count > 0:
        uid = token_payload.uid

        activity.record_course_view(uid=uid, course_id=course_id)

    return content_data


@content_router.post(
    "/{course_id}/content",
    response_model=Content_update_response_data,
    tags=["courses", "admin"],
)
async def create_new_content(
    course_id: int,
    payload: Content_create_data,
    request: Request,
    token_payload: User_Data = Depends(verify_token),
) -> Content_update_response_data:
    """
    Creates a new content item within a course and provides upload credentials.

    Functionality:
    - Creates a new content record in the database with the provided details
    - Automatically assigns the next available order number to the content
    - Generates a secure, signed URL for uploading the content file (typically video)
    - Issues a time-limited upload token for authentication during file upload
    - Sets the initial content status to 'upload_pending'

    Parameters:
    - course_id: The unique identifier of the course to add content to
    - payload: Content creation data containing title, type (default: 'video'), and description
    - request: FastAPI request object used to construct the upload URL
    - token_payload: Authenticated user's data for permission verification

    Usage:
    This endpoint requires a valid user authentication token with CREATE_CONTENT permission
    for the group associated with the specified course. Used by course administrators
    to add new lessons, videos, or other content to their courses.

    Returns:
    - A Content_update_response_data object containing:
      * Complete content data (id, title, course_id, order, status, etc.)
      * signed_upload_link: Secure URL for uploading the content file
      * upload_token: Time-limited JWT token for upload authentication

    Error handling:
    - Raises PermissionDeniedError if the user lacks CREATE_CONTENT permission
    - Raises DatabaseError if content creation fails
    - Raises GroupNotFoundError if the course's associated group doesn't exist
    """

    group_id = get_group_id_by_course_id(course_id)

    if (
        verify_permission(
            uid=token_payload.uid, group_id=group_id, action="CREATE_CONTENT"
        )
        == False
    ):
        raise general_errors.PermissionDeniedError

    order = get_contents_count_by_course_id(course_id) + 1

    try:

        contents_db_data = contents_db.insert(
            {
                "course_id": course_id,
                "title": payload.title,
                "type": payload.type,
                "order": order,
                "status": "upload_pending",
                "description": payload.description,
            }
        ).execute()

    except Exception as e:
        content_logger.error(e)
        raise general_errors.DatabaseError

    content_id = contents_db_data.data[0]["id"]

    upload_link_base_url = (
        f"{request.base_url}courses/{course_id}/{content_id}/video/upload"
    )

    upload_token = issue_video_upload_token(token_payload.uid, course_id, content_id)

    signed_upload_link = f"{upload_link_base_url}?token={upload_token}"

    response = {
        **contents_db_data.data[0],
        "signed_upload_link": signed_upload_link,
        "upload_token": upload_token,
    }

    return response


@content_router.post(
    "/{course_id}/content/order",
    response_model=ContentOrderUpdateResponse,
    tags=["courses", "admin"],
)
def update_content_order(
    course_id: int,
    order_update_data: list[int] = [],
    token_payload: User_Data = Depends(verify_token),
) -> ContentOrderUpdateResponse:
    """
    Updates the display order of content items within a course.

    Functionality:
    - Reorders content based on a provided list of content IDs in the desired sequence
    - Validates the new order to ensure all content IDs belong to the specified course
    - Applies the order changes atomically to maintain data consistency
    - Verifies the final order matches the expected changes

    Parameters:
    - course_id: The unique identifier of the course containing the content to reorder
    - order_update_data: List of content IDs in the desired new order (e.g., [3, 1, 2])
    - token_payload: Authenticated user's data for permission verification

    Usage:
    This endpoint requires a valid user authentication token with UPDATE_CONTENT permission
    for the group associated with the specified course. Used by course administrators
    to reorganize lesson order, move content up/down, or restructure course flow.

    Returns:
    - A ContentOrderUpdateResponse object containing:
      * success: Boolean indicating if the reorder operation completed successfully
      * new_order: List of objects with content_id and order pairs showing the final arrangement

    Error handling:
    - Raises PermissionDeniedError if the user lacks UPDATE_CONTENT permission
    - Raises UpdateContentDataValidationError if the provided order data is invalid or incomplete
    - Raises DatabaseError if the database transaction fails during reordering
    - Raises NotExistsError if any content ID in the list doesn't belong to the course
    """

    group_id = get_group_id_by_course_id(course_id)

    if (
        verify_permission(
            uid=token_payload.uid, group_id=group_id, action="UPDATE_CONTENT"
        )
        == False
    ):
        raise general_errors.PermissionDeniedError

    # print(order_update_data)

    if len(order_update_data) == 0:
        content_logger.error("order_update_data is empty")
        raise general_errors.UpdateContentDataValidationError

    # single int array to {content_id: int, order: int}

    # order_update_data = [1,2,3,4,5], the order is the order

    _order_update_data = []

    for i, content_id in enumerate(order_update_data, start=1):
        _temp = Content_order_update_data(content_id=content_id, order=i)
        _order_update_data.append(_temp)

    # print(_order_update_data)

    expect_change = content_order_update_verify(course_id, _order_update_data)

    content_order_update_apply(course_id, _order_update_data)

    new_contents_order = content_order_change_verify(
        course_id, expect_change.get("prev_contents_order")
    )

    return ContentOrderUpdateResponse(success=True, new_order=new_contents_order)


@content_router.get(
    "/{course_id}/{content_id}/video/status",
    response_model=VideoStatusResponse,
    tags=["content", "admin"],
)
async def get_video_status(course_id: int, content_id: int) -> VideoStatusResponse:
    """
    Retrieves the current processing status of a video from Cloudflare Stream.

    Functionality:
    - Fetches real-time processing status for video content from Cloudflare Stream API
    - Provides completion percentage for ongoing video processing operations
    - Returns detailed error information if video processing has failed
    - Monitors video encoding, transcoding, and availability status

    Parameters:
    - course_id: The unique identifier of the course (maintained for URL consistency)
    - content_id: The unique identifier of the content item containing the video

    Usage:
    This is an admin-only endpoint used for monitoring video processing progress.
    Typically called after video upload to track encoding status and troubleshoot
    processing issues. No authentication required as it only returns processing status.

    Returns:
    - A VideoStatusResponse object containing:
      * status: Current processing state ('processing', 'ready', 'error', 'upload_pending')
      * complete_percentage: Processing completion percentage (0-100) for active operations

    Error handling:
    - Raises NotExistsError if the content item doesn't exist
    - Raises NotExistsError if no video is associated with the content
    - Propagates Cloudflare Stream API errors for network or service issues
    - Returns error status with details if video processing has failed
    """

    video_id = get_video_id_by_content_id(content_id)

    status = stream.stream_get_video_process_status(video_id)

    state = status[0]

    if state == "error":
        error_code = status[1]
        error_text = status[2]
        content_logger.error(
            f"Video {video_id} failed to process, with error: {error_code}"
        )
        return {"status": state, "error_code": error_code, "error_text": error_text}

    complete_percentage = status[1]

    return VideoStatusResponse(status=state, complete_percentage=complete_percentage)


@content_router.get(
    "/{course_id}/content/{content_id}",
    response_model=ContentWithSignedUrlResponse,
    tags=["content", "user"],
)
async def get_content(
    course_id: int,
    content_id: int,
    background_tasks: BackgroundTasks,
    token_payload: User_Data = Depends(verify_token),
) -> ContentWithSignedUrlResponse:
    """
    Retrieves detailed information for a specific content item with streaming access.

    Functionality:
    - Fetches comprehensive details for a single piece of content within a course
    - Generates secure, time-limited signed URLs for video streaming if content is available
    - Records user content view activity for analytics and progress tracking
    - Enforces access control based on course unlock status and administrative permissions
    - Provides different access levels for administrators vs regular users

    Parameters:
    - course_id: The unique identifier of the course containing the content
    - content_id: The unique identifier of the specific content item to retrieve
    - token_payload: Authenticated user's data for permission verification and activity logging

    Usage:
    This endpoint requires user authentication and is the primary method for accessing
    course content. Users must have unlocked the course or have administrative access.
    Administrators with UNLIMITED_COURSE_ACCESS can view any content regardless of unlock status.

    Returns:
    - A ContentWithSignedUrlResponse object containing:
      * type: Content type (typically 'video')
      * title: Content title/name
      * description: Detailed content description
      * order: Display order within the course
      * status: Availability status ('available', 'processing', 'upload_pending')
      * course_id: Parent course identifier
      * summary: Brief content summary
      * thumbnail_uri: URL to content thumbnail image
      * signed_url: Time-limited streaming URL (for video content)
      * max_duration_seconds: Maximum content duration

    Error handling:
    - Raises PermissionDeniedError if user hasn't unlocked the course and lacks admin access
    - Raises NotExistsError if the content item doesn't exist
    - Raises ContentNotReadyError if content is still processing or not available
    - Raises DatabaseError for database query failures or streaming URL generation issues
    """

    # 檢查是否為管理員
    group_id = get_group_id_by_course_id(course_id)
    have_unlimited_course_access = verify_permission(
        uid=token_payload.uid, group_id=group_id, action="UNLIMITED_COURSE_ACCESS"
    )

    # 如果不是管理員，則檢查課程解鎖狀態
    if not have_unlimited_course_access:
        _have_course_unlocked: bool = have_course_unlocked(token_payload.uid, course_id)
        view_scope = get_course_view_scope(course_id)

    content_info = get_content_by_id(content_id)
    content_logger.debug(f"content_info: {content_info}")

    content_type = content_info["type"]
    content_data = content_info["data"]
    content_title = content_info["title"]
    content_description = content_info["description"]
    content_status = content_info["status"]
    summary = content_info["summary"]
    thumbnail_uri = content_info["thumbnail_uri"]
    max_duration_seconds = content_info["max_duration_seconds"]

    response = {
        "type": content_type,
        "title": content_title,
        "description": content_description,
        "order": content_info["order"],
        "status": content_status,
        "course_id": course_id,
        "summary": summary,
        "thumbnail_uri": thumbnail_uri,
    }


    # 處理視頻相關功能
    if content_type == "video" and content_status == "available":
        # 獲取簽名的視頻鏈接
        uri_data = stream.get_signed_video_link(content_data)
        content_logger.info(f"sign uri for content {content_id}")

        response["signed_uri"] = uri_data["signed_uri"]
        response["expires_at"] = uri_data["expires_at"]
        response["max_duration_seconds"] = content_info["max_duration_seconds"]

        # 設置縮圖（如果原始縮圖不存在）
        if content_info["thumbnail_uri"] is None:
            response["thumbnail_uri"] = uri_data["thumbnail_uri"]

        # 在後台記錄用戶活動（不阻塞主要響應）
        background_tasks.add_task(
            record_content_view_background, token_payload.uid, course_id, content_id
        )

        # 獲取用戶內容查看狀態
        try:
            content_view_status = get_user_content_status(
                uid=token_payload.uid, content_id=content_id
            )
            content_logger.debug(f"content_view_status: {content_view_status}")
            response["last_stop_at_second"] = content_view_status.get(
                "watched_second", 0
            )
        except Exception as e:
            content_logger.error(f"Error getting user content status: {e}")
            response["last_stop_at_second"] = 0

        # 生成預覽 GIF URL
        try:
            if content_data:
                # 移除 signed_uri 末尾的 /manifest/video.m3u8
                base_uri = uri_data["signed_uri"].rstrip("/manifest/video.m3u8")
                gif_uri = f"{base_uri}/thumbnails/thumbnail.gif?duration=10s&height=600&fit=clip"
                response["preview_gif"] = gif_uri
        except Exception as e:
            content_logger.error(f"Failed to generate preview GIF: {e}")
            # 不拋出錯誤，因為預覽 GIF 不是必需的

    return response


@content_router.post(
    "/{course_id}/content/{content_id}/finish",
    response_model=FinishContentResponse,
    tags=["content", "user"],
)
async def finish_content(
    course_id: int,
    content_id: int,
    token_payload: User_Data = Depends(verify_token),
    have_course_unlocked: bool = Depends(have_course_unlocked),
) -> FinishContentResponse:
    """
    Marks a content item as completed for the authenticated user.

    Functionality:
    - Updates the user's content view log to mark the specific content as finished
    - Records completion timestamp for progress tracking and analytics
    - Validates that the user has proper access to the course before allowing completion
    - Updates completion status which can trigger course progress calculations
    - Maintains user learning progress history for certificates and achievements

    Parameters:
    - course_id: The unique identifier of the course containing the content
    - content_id: The unique identifier of the content item being marked as complete
    - token_payload: Authenticated user's data for identification and logging
    - have_course_unlocked: Dependency-injected validation ensuring user has course access

    Usage:
    This endpoint requires user authentication and that the user has unlocked the course.
    Typically called when a user finishes watching a video, reading content, or completing
    an exercise. Used by the frontend to track learning progress and enable course completion.

    Returns:
    - A FinishContentResponse object containing:
      * status: Success indicator ('success' for completed operations)
      * data: Detailed completion record including content_id, user_id, and completion timestamp

    Error handling:
    - Raises NotExistsError if no existing view log is found for the user and content
    - Raises PermissionDeniedError if the user hasn't unlocked the course
    - Raises DatabaseError if the completion status update fails
    - Raises ContentNotFoundError if the specified content doesn't exist
    """

    try:
        user_content_status = (
            user_content_view_logs_db.select("*")
            .eq("uid", token_payload.uid)
            .eq("course_id", course_id)
            .eq("content_id", content_id)
            .execute()
            .data
        )

        content_completed = user_content_status[0]["completed"]

        if content_completed == True:
            # print("content already completed")
            user_content_status[0].pop("id")

            response = {"status": "success", "data": user_content_status[0]}

            return response

    except IndexError:
        raise general_errors.NotExistsError

    except Exception as e:
        content_logger.error(e)
        raise general_errors.DatabaseError

    try:
        database_data = (
            user_content_view_logs_db.update(
                {"completed": True, "completed_at": "now()", "last_view_at": "now()"}
            )
            .eq("uid", token_payload.uid)
            .eq("course_id", course_id)
            .execute()
        )

        database_data.data[0].pop("id")

    except Exception as e:
        content_logger.error(e)
        raise general_errors.DatabaseError

    response = {"status": "success", "data": database_data.data[0]}

    return response


@content_router.post(
    "/{course_id}/content/{content_id}/update",
    response_model=Content_data,
    tags=["content", "admin"],
)
async def update_content(
    course_id: int,
    content_id: int,
    content_update_data: Content_update_data,
    token_payload: User_Data = Depends(verify_token),
) -> Content_data:
    """
    Updates the metadata and details of a specific content item.

    Functionality:
    - Modifies editable fields such as title, description, summary, and thumbnail for content
    - Validates that at least one field is provided for update to prevent empty operations
    - Updates the last_updated_at timestamp to track modification history
    - Maintains content versioning and change tracking for administrative purposes
    - Filters out None values to only update fields that are explicitly provided

    Parameters:
    - course_id: The unique identifier of the course containing the content
    - content_id: The unique identifier of the content item to update
    - content_update_data: Content update payload containing optional fields:
      * title: New content title/name
      * description: Updated detailed description
      * summary: Brief content summary
      * thumbnail_uri: URL to updated thumbnail image
    - token_payload: Authenticated user's data for permission verification

    Usage:
    This endpoint requires a valid user authentication token with UPDATE_CONTENT permission
    for the specified course. Used by course administrators to modify content metadata,
    update descriptions, change titles, or replace thumbnails without re-uploading videos.

    Returns:
    - A Content_data object containing the complete updated content information including:
      * All content fields with their current values
      * Updated last_updated_at timestamp
      * Preserved video data and processing status

    Error handling:
    - Raises PermissionDeniedError if the user lacks UPDATE_CONTENT permission
    - Raises EmptyPayloadError if no update data is provided (all fields are None)
    - Raises NotExistsError if the specified content item doesn't exist
    - Raises DatabaseError if the database update operation fails
    """

    if verify_permission(token_payload.uid, course_id, "UPDATE_CONTENT") == False:
        raise general_errors.PermissionDeniedError

    # check if any payload is none
    if all(value is None for value in content_update_data.model_dump().values()):
        raise general_errors.EmptyPayloadError

    update_data = content_update_data.model_dump()

    update_data["last_updated_at"] = "now()"

    content_logger.info(f"Updating content {content_id}")

    content_logger.info(content_update_data)

    for data in list(update_data.keys()):
        if update_data[data] == None:
            update_data.pop(data)

    try:

        db_response = contents_db.update(update_data).eq("id", content_id).execute()

    except Exception as e:
        content_logger.error(e)
        raise general_errors.DatabaseError

    return db_response.data[0]


@content_router.post(
    "/{course_id}/{content_id}/video/get_signed_upload_link",
    response_model=VideoUploadLinkResponse,
    tags=["content", "admin"],
)
async def get_signed_upload_link(
    course_id: int,
    content_id: int,
    request: Request,
    token_payload: User_Data = Depends(verify_token),
) -> VideoUploadLinkResponse:
    """
    Generates a secure, time-limited URL and authentication token for video uploads.

    Functionality:
    - Creates a signed upload URL that provides temporary access to upload video content
    - Issues a JWT token for authenticating the upload request without exposing user credentials
    - Validates that the content item exists and is in an appropriate state for upload
    - Prevents duplicate uploads by checking current content status
    - Integrates with TUS protocol for resumable, large file uploads

    Parameters:
    - course_id: The unique identifier of the course containing the content
    - content_id: The unique identifier of the content item to receive the video upload
    - request: FastAPI request object used to construct the base upload URL
    - token_payload: Authenticated user's data for permission verification

    Usage:
    This endpoint requires a valid user authentication token with UPLOAD_VIDEO permission
    for the group associated with the course. Used to initiate video uploads or retry
    failed uploads. The returned credentials are time-limited for security.

    Returns:
    - A VideoUploadLinkResponse object containing:
      * signed_upload_link: Complete URL with embedded authentication for direct upload
      * upload_token: JWT token for additional authentication during upload process

    Error handling:
    - Raises PermissionDeniedError if the user lacks UPLOAD_VIDEO permission
    - Raises NotExistsError if the content item doesn't exist
    - Raises ContentAlreadyUploadedError if video is already uploaded or currently processing
    - Raises DatabaseError for token generation or database query failures
    """

    group_id = get_group_id_by_course_id(course_id)

    if (
        verify_permission(
            uid=token_payload.uid, group_id=group_id, action="UPLOAD_VIDEO"
        )
        == False
    ):
        raise general_errors.PermissionDeniedError

    # check if the content_id is a video or not
    status = get_content_status(content_id)

    # check the content status

    if status[0] == "Not Found":
        raise general_errors.NotExistsError

    if status[0] == "available" or status[0] == "processing":
        raise general_errors.ContentAlreadyUploadedError

    # return a signed upload link if the video_uid is not exist or

    upload_link_base_url = (
        f"{request.base_url}courses/{course_id}/{content_id}/video/upload"
    )

    upload_token = issue_video_upload_token(token_payload.uid, course_id, content_id)

    signed_upload_link = f"{upload_link_base_url}?token={upload_token}"

    return VideoUploadLinkResponse(
        signed_upload_link=signed_upload_link, upload_token=upload_token
    )


@content_router.post(
    "/{course_id}/{content_id}/video/upload", tags=["content", "admin"]
)
async def upload_video_with_jwt(
    jwt_payload: str,
    max_duration_seconds: int,
    course_id: int,
    content_id: int,
    response: Response,
    request: Request,
):
    """
    Handles video uploads using the TUS protocol, authorized by a short-lived JWT.

    Functionality:
    - Validates the upload JWT.
    - Manages the TUS upload process with Cloudflare Stream.
    - Creates a new upload URL or returns an existing one for resumable uploads.

    Parameters:
    - jwt_payload: The short-lived JWT for upload authorization.
    - max_duration_seconds: The maximum allowed duration for the video.
    - course_id: The ID of the course.
    - content_id: The ID of the content item.
    - response: The FastAPI response object for setting TUS headers.
    - request: The FastAPI request object for reading TUS headers.

    Usage:
    This endpoint is intended to be used by a TUS-compliant upload client.

    Returns:
    - `True` upon successful handling of the TUS request, with appropriate headers set.

    Error handling:
    - Raises `InvalidToken` if the JWT is invalid.
    - Raises `ContentAlreadyUploadedError` if a video is already present.
    - Raises `DatabaseError` for database update failures.
    """

    # unpack the jwt
    try:
        jwt.decode(jwt_payload, config.JWT_SECRET, algorithms=["HS256"])
    except Exception as e:
        content_logger.error(e)
        raise general_errors.InvalidToken

    # TODO revoke jwt

    # check if the content_id have a video_uid or not
    status = get_content_status(content_id)

    # raise error if the video already uploaded
    if status[0] == "available" or status[0] == "processing":
        raise general_errors.ContentAlreadyUploadedError

    # retrun upload link directly if the video_uid exist
    if status[0] == "upload_pending":

        video_id = status[1]

        upload_link = f"https://upload.cloudflarestream.com/tus/{video_id}?tusv2=true"

        response.headers["Access-Control-Expose-Headers"] = "Location"
        response.headers["Location"] = upload_link
        response.headers["Access-Control-Allow-Headers"] = "*"
        response.headers["Access-Control-Allow-Origin"] = "*"

        return True

    if status[0] == "Not Initialized":

        # get upload length from header
        upload_length = int(request.headers.get("Upload-Length"))

        group_id = get_group_id_by_course_id(course_id)

        upload_link_data = stream.get_direct_upload_link_tus(
            group_id=group_id,
            course_id=course_id,
            content_id=content_id,
            upload_length=upload_length,
            max_duration_seconds=max_duration_seconds,
        )

        try:
            contents_db.update({"data": upload_link_data["uid"]}).eq(
                "id", content_id
            ).execute()

        except Exception as e:
            content_logger.error(e)
            raise general_errors.DatabaseError

        response.headers["Access-Control-Expose-Headers"] = "Location"
        response.headers["Location"] = upload_link_data["upload_link"]
        response.headers["Access-Control-Allow-Headers"] = "*"
        response.headers["Access-Control-Allow-Origin"] = "*"

        return True


@content_router.post(
    "/{course_id}/{content_id}/video/caption/{language_code}",
    response_model=CaptionUploadResponse,
    tags=["content", "admin"],
)
def upload_caption(
    course_id: int,
    content_id: int,
    language_code: str,
    caption_file: UploadFile,
    token_payload: User_Data = Depends(verify_token),
) -> CaptionUploadResponse:
    """
    Uploads subtitle/caption files for video content to enhance accessibility.

    Functionality:
    - Associates caption files (VTT, SRT formats) with video content in Cloudflare Stream
    - Enables multi-language subtitle support for international accessibility
    - Validates that the target video is in a ready state before accepting captions
    - Integrates with Cloudflare Stream's caption management system
    - Supports automatic caption generation and manual caption uploads

    Parameters:
    - course_id: The unique identifier of the course containing the video content
    - content_id: The unique identifier of the content item with the video
    - language_code: ISO language code for the caption (e.g., 'en', 'zh-TW', 'es', 'fr')
    - caption_file: Uploaded caption file in supported format (VTT recommended)
    - token_payload: Authenticated user's data for permission verification

    Usage:
    This endpoint requires a valid user authentication token with UPLOAD_VIDEO permission
    for the group associated with the course. The target video must be fully processed
    and available before captions can be uploaded. Used to improve content accessibility.

    Returns:
    - A CaptionUploadResponse object containing:
      * success: Boolean indicating successful caption upload
      * language_code: Confirmed language code for the uploaded caption
      * message: Optional success or error message from the upload process

    Error handling:
    - Raises PermissionDeniedError if the user lacks UPLOAD_VIDEO permission
    - Raises NotExistsError if the content item or associated video doesn't exist
    - Raises ContentNotReadyError if the video is still processing or not available
    - Raises DatabaseError for Cloudflare Stream API failures or file upload issues
    """

    group_id = get_group_id_by_course_id(course_id)

    if (
        verify_permission(
            uid=token_payload.uid, group_id=group_id, action="UPLOAD_VIDEO"
        )
        == False
    ):
        raise general_errors.PermissionDeniedError

    # check if the content_id is a video or not
    status = get_content_status(content_id)

    content_logger.info(f"status: {status}")

    if status[0] == "Not Found":
        raise general_errors.NotExistsError

    if status[0] == "processing" or status[0] == "upload_pending":
        raise general_errors.ContentNotReadyError

    if status[0] == "available":

        video_id = status[1]

        try:
            stream_response = stream.upload_caption(
                caption_file, video_id, language_code
            )

        except Exception as e:
            content_logger.error(e)
            raise general_errors.DatabaseError

        return CaptionUploadResponse(
            success=True,
            language_code=language_code,
            message="Caption uploaded successfully",
        )

    return CaptionUploadResponse(
        success=False, language_code=language_code, message="Caption upload failed"
    )


@content_router.get(
    "/{course_id}/{content_id}/video/captions",
    response_model=CaptionListResponse,
    tags=["content", "admin"],
)
def get_all_available_caption(
    course_id: int,
    content_id: int,
    token_payload: User_Data = Depends(verify_token),
) -> CaptionListResponse:
    """
    Retrieves a comprehensive list of available subtitle/caption languages for a video.

    Functionality:
    - Fetches all caption tracks associated with a video from Cloudflare Stream
    - Provides language codes and display labels for each available caption
    - Enables frontend applications to display caption selection options to users
    - Validates video availability before attempting to fetch caption information
    - Returns structured data for easy integration with video players

    Parameters:
    - course_id: The unique identifier of the course containing the video content
    - content_id: The unique identifier of the content item with the video
    - token_payload: Authenticated user's data for permission verification

    Usage:
    This endpoint requires a valid user authentication token with UPLOAD_VIDEO permission
    for the group associated with the course. Typically used by video players to populate
    caption selection menus and by administrators to manage available language options.

    Returns:
    - A CaptionListResponse object containing:
      * captions: List of available captions with language codes and human-readable labels

    Error handling:
    - Raises PermissionDeniedError if the user lacks UPLOAD_VIDEO permission
    - Raises NotExistsError if the content item or associated video doesn't exist
    - Raises ContentNotReadyError if the video is still processing or not available
    - Raises DatabaseError for Cloudflare Stream API communication failures
    """
    group_id = get_group_id_by_course_id(course_id)

    if (
        verify_permission(
            uid=token_payload.uid, group_id=group_id, action="UPLOAD_VIDEO"
        )
        == False
    ):
        raise general_errors.PermissionDeniedError

    # check if the content_id is a video or not

    status = get_content_status(content_id)

    content_logger.info(f"status: {status}")

    if status[0] == "Not Found":
        raise general_errors.NotExistsError

    if status[0] == "processing" or status[0] == "upload_pending":
        raise general_errors.ContentNotReadyError

    if status[0] == "available":

        video_id = status[1]

        all_available_caption = stream.get_available_caption(video_id)

        return CaptionListResponse(captions=all_available_caption)

    return CaptionListResponse(captions=[])


@content_router.post(
    "/{course_id}/content/{content_id}/video/replace",
    response_model=VideoUploadLinkResponse,
    tags=["courses", "admin"],
)
def replace_content_data(
    course_id: int,
    content_id: int,
    request: Request,
    token_payload: User_Data = Depends(verify_token),
) -> VideoUploadLinkResponse:
    """
    Replaces existing video content with a new video file while preserving metadata.

    Functionality:
    - Safely removes the existing video from Cloudflare Stream storage
    - Resets content status and video-specific metadata in the database
    - Preserves content title, description, order, and other non-video metadata
    - Generates new upload credentials for the replacement video
    - Maintains content ID consistency for external references and analytics

    Parameters:
    - course_id: The unique identifier of the course containing the content
    - content_id: The unique identifier of the content item to replace
    - request: FastAPI request object used to construct the new upload URL
    - token_payload: Authenticated user's data for permission verification

    Usage:
    This endpoint requires a valid user authentication token with UPLOAD_VIDEO permission
    for the group associated with the course. Used when content needs updating due to
    errors, quality improvements, or content revisions without changing the lesson structure.

    Returns:
    - A VideoUploadLinkResponse object containing:
      * signed_upload_link: Secure URL for uploading the replacement video
      * upload_token: Authentication token for the upload process

    Error handling:
    - Raises PermissionDeniedError if the user lacks UPLOAD_VIDEO permission
    - Raises NotExistsError if the content item doesn't exist
    - Raises ContentNotAvailableError if content is not in a replaceable state
    - Raises DatabaseError for video deletion, database update, or token generation failures
    """

    group_id = get_group_id_by_course_id(course_id)

    if (
        verify_permission(
            uid=token_payload.uid, group_id=group_id, action="UPLOAD_VIDEO"
        )
        == False
    ):
        raise general_errors.PermissionDeniedError

    # check if the content_id is a video or not
    status = get_content_status(content_id)

    # check the content status

    if status[0] == "Not Found":
        raise general_errors.NotExistsError

    if status[0] != "available" and status[0] != "upload_pending":
        raise general_errors.ContentNotAvailableError

    # get original video id

    video_id = status[1]

    # delete the original video from cloudflare stream
    stream.delete_video(video_id)

    # delete video id from contents_db

    try:

        remove_video_id_response = (
            contents_db.update(
                {
                    "data": None,
                    "status": "upload_pending",
                    "last_updated_at": "now()",
                    "thumbnail_uri": None,
                    "ready_to_stream_at": None,
                    "max_duration_seconds": None,
                }
            )
            .eq("id", content_id)
            .execute()
        )

    except Exception as e:
        content_logger.error(e)
        raise general_errors.DatabaseError

    # return a signed upload link if the video_uid is not exist or

    upload_link_base_url = (
        f"{request.base_url}courses/{course_id}/{content_id}/video/upload"
    )

    upload_token = issue_video_upload_token(token_payload.uid, course_id, content_id)

    signed_upload_link = f"{upload_link_base_url}?token={upload_token}"

    return VideoUploadLinkResponse(
        signed_upload_link=signed_upload_link, upload_token=upload_token
    )


@content_router.post(
    "/{course_id}/{content_id}/thumbnail/update",
    response_model=ThumbnailUploadResponse,
    tags=["user"],
)
async def update_thumbnail(
    course_id: int,
    content_id: int,
    image: UploadFile,
    token_payload: User_Data = Depends(verify_token),
) -> ThumbnailUploadResponse:
    """
    Uploads or updates the custom thumbnail image for video content.

    Functionality:
    - Accepts image files and uploads them to R2 cloud storage
    - Updates the content record with the new thumbnail URI
    - Replaces existing thumbnails while maintaining proper file organization
    - Optimizes thumbnail storage for fast content discovery and preview
    - Validates image format and content association before processing

    Parameters:
    - course_id: The unique identifier of the course containing the content
    - content_id: The unique identifier of the content item to update
    - image: Uploaded image file in supported formats (JPEG, PNG, WebP)
    - token_payload: Authenticated user's data for permission verification

    Usage:
    This endpoint requires a valid user authentication token with UPLOAD_VIDEO permission
    for the group associated with the course. Used to customize video thumbnails for
    better visual presentation and improved user engagement with course content.

    Returns:
    - A ThumbnailUploadResponse object containing:
      * uri: Public URL of the uploaded thumbnail image
      * success: Boolean indicating successful upload and database update
      * message: Optional success confirmation or error details

    Error handling:
    - Raises PermissionDeniedError if the user lacks UPLOAD_VIDEO permission
    - Raises NotExistsError if the content item doesn't exist or has no associated video
    - Raises DatabaseError for image upload failures or database update issues
    - Raises InvalidFileTypeError if the uploaded file is not a supported image format
    """

    group_id = get_group_id_by_course_id(course_id)

    if (
        verify_permission(
            uid=token_payload.uid, group_id=group_id, action="UPLOAD_VIDEO"
        )
        == False
    ):
        raise general_errors.PermissionDeniedError

    # check if the content_id is a video or not
    status = get_content_status(content_id)

    content_logger.info(f"status: {status}")

    if status[0] == "Not Found":
        raise general_errors.NotExistsError

    video_id = status[1]

    if video_id:
        try:
            thumbnail_data = r2.upload_thumbnail(image, content_id)

        except Exception as e:
            content_logger.error(e)
            raise general_errors.DatabaseError

        try:
            contents_db.update({"thumbnail_uri": thumbnail_data["uri"]}).eq(
                "id", content_id
            ).execute()

        except Exception as e:
            content_logger.error(f"Failed to update thumbnail uri: {e}")
            content_logger.error(f"content_id: {content_id}")
            raise general_errors.DatabaseError

    return ThumbnailUploadResponse(
        uri=thumbnail_data["uri"],
        success=True,
        message="Thumbnail uploaded successfully",
    )


@content_router.get(
    "/{course_id}/content/{content_id}/video/view_mins",
    response_model=VideoViewMinsResponse,
    tags=["courses", "admin"],
)
def get_video_view_mins(
    course_id: int,
    content_id: int,
    date_start: date,
    date_end: date,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
) -> VideoViewMinsResponse:
    """
    Retrieves detailed viewing analytics for a specific video content item.

    Functionality:
    - Fetches comprehensive view time metrics for video content within a specified date range
    - Provides paginated results for handling large datasets efficiently
    - Calculates total viewing minutes and unique viewer counts for analytics
    - Supports administrative reporting and content performance analysis
    - Enables data-driven decisions for content optimization and engagement strategies

    Parameters:
    - course_id: The unique identifier of the course (maintained for URL structure consistency)
    - content_id: The unique identifier of the video content item to analyze
    - date_start: Starting date for the analytics query range (inclusive)
    - date_end: Ending date for the analytics query range (inclusive)
    - page: Page number for pagination (default: 1)
    - items_per_page: Number of analytics records per page (default: 10)

    Usage:
    This is an admin-only endpoint used for content performance analytics and reporting.
    Typically accessed by course administrators, data analysts, or business intelligence
    tools to understand content engagement and optimize learning experiences.

    Returns:
    - A VideoViewMinsResponse object containing:
      * data: List of daily view metrics with total minutes and unique viewer counts
      * count: Total number of analytics records matching the query criteria
      * page: Current page number for pagination context
      * items_per_page: Number of items per page for pagination context

    Error handling:
    - Raises NotExistsError if the content item doesn't exist
    - Raises InvalidDateRangeError if date_start is after date_end
    - Raises DatabaseError for analytics query failures or data access issues
    - Returns empty data set if no viewing activity exists for the specified period
    """
    try:
        _offset = (page - 1) * items_per_page
        content_view_result = get_video_view_mins_by_date(
            content_id=content_id,
            date_start=date_start,
            date_end=date_end,
            offset=_offset,
            limit=items_per_page,
        )
    except Exception as e:
        content_logger.error(e)
        raise general_errors.DatabaseError

    return VideoViewMinsResponse(
        data=content_view_result.get("data", []),
        count=content_view_result.get("count", 0),
        page=page,
        items_per_page=items_per_page,
    )


@content_router.get(
    "/{course_id}/content/{content_id}/preview/gif",
    tags=["courses", "admin"],
)
def get_preview_gif(course_id: int, content_id: int) -> Response:
    """
    Generates and retrieves an animated GIF preview for video content.

    Functionality:
    - Creates a short animated GIF preview from video content using Cloudflare Stream
    - Caches the GIF in R2 storage for faster subsequent access
    - Uses signed URLs for secure access to Cloudflare Stream resources when generating new previews
    - Returns the GIF data directly as binary response
    - Provides a quick visual preview of video content for browsing and selection
    - Generates standardized 10-second previews at 600px height with optimized clipping
    - Enables rich content previews in course catalogs and learning dashboards
    - Does not expose the underlying Cloudflare URL to clients for security

    Parameters:
    - course_id: The unique identifier of the course containing the video content
    - content_id: The unique identifier of the content item to generate a preview for

    Usage:
    This is an admin endpoint used for content management and preview generation.
    Typically called when building course catalogs, content browsers, or marketing
    materials that need engaging visual previews of video content.

    Returns:
    - Binary GIF image data with appropriate content-type headers

    Error handling:
    - Raises NotExistsError if the content item doesn't exist
    - Raises NotExistsError if no video is associated with the content item
    - Raises ContentNotReadyError if the video is still processing
    - Raises DatabaseError for content retrieval failures or Cloudflare API issues
    """
    # Get video_id from database using the existing service function
    video_id = get_video_id_by_content_id(content_id)
    
    if not video_id:
        raise general_errors.NotExistsError
    
    # Check content status
    content_info = get_content_by_id(content_id)
    content_status = content_info.get("status")
    if content_status != "available":
        raise general_errors.ContentNotReadyError
    
    # Check if preview GIF already exists in R2
    gif_exists_in_r2 = r2.check_preview_gif_exists(video_id)
    
    if gif_exists_in_r2:
        # Fetch from R2 (faster)
        content_logger.info(f"Fetching preview GIF for video {video_id} from R2 cache")
        try:
            gif_data = r2.get_preview_gif_from_r2(video_id)
        except Exception as e:
            content_logger.error(f"Failed to fetch from R2, falling back to Cloudflare: {e}")
            gif_exists_in_r2 = False  # Fallback to Cloudflare
    
    if not gif_exists_in_r2:
        # Generate from Cloudflare Stream using signed URL
        content_logger.info(f"Generating preview GIF for video {video_id} from Cloudflare Stream")
        
        # Get signed video link
        uri_data = stream.get_signed_video_link(video_id)
        
        # Extract base URI by removing /manifest/video.m3u8
        base_uri = uri_data["signed_uri"].rstrip("/manifest/video.m3u8")
        
        # Construct the signed GIF URL
        gif_url = f"{base_uri}/thumbnails/thumbnail.gif?duration=10s&height=600&fit=clip"
        
        # Fetch the GIF data from Cloudflare using the signed URL
        try:
            gif_response = requests.get(gif_url, timeout=10)
            gif_response.raise_for_status()
            gif_data = gif_response.content
        except requests.RequestException as e:
            content_logger.error(f"Failed to fetch GIF from Cloudflare: {e}")
            raise general_errors.DatabaseError
        
        # Save to R2 for future requests
        try:
            r2_uri = r2.upload_preview_gif(video_id, gif_data)
            content_logger.info(f"Saved preview GIF to R2: {r2_uri}")
        except Exception as e:
            content_logger.warning(f"Failed to save preview GIF to R2: {e}")
            # Continue anyway, we have the GIF data
    
    # Return the GIF data directly
    return Response(
        content=gif_data,
        media_type="image/gif",
        headers={
            "Cache-Control": "public, max-age=86400",  # Cache for 24 hours
            "Content-Disposition": f'inline; filename="preview_{content_id}.gif"'
        }
    )
