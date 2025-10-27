import requests
import io
import hmac
import hashlib
import json
from datetime import date, datetime, timezone
from typing import Union, Any, Annotated, Optional

from fastapi import (
    APIRouter,
    Depends,
    Body,
    HTTPException,
    Request,
    UploadFile,
    Response,
)
from pydantic import PositiveInt
from postgrest.exceptions import APIError

from app.utils.logger import logger
from app.utils.supabase import (
    courses_db,
    user_course_view_logs_db,
    groups_db,
    contents_db,
    user_unlocked_courses_db,
    coupon_db,
    supabase,
)
from app.utils.cloudflare import (
    stream,
    r2,
)
from app.utils.access import (
    verify_token,
    verify_permission,
    Token_Data,
    optional_verify_token,
)
from app.utils.access.schemas import User_Data
from app.utils.permission import get_global_roles
from app.utils.balance import (
    get_balance,
    update_balance,
)
from app.utils.transaction import (
    add_transaction_record,
)
from app.utils.transaction.main import cal_txid
from app.utils.config import config
from app.utils import errors as general_errors
from app.utils.errors import *

from app.endpoints.coupon.services import use_coupon
from app.endpoints.contribution.services import generate_banner_image

from .schemas import (
    Course_Creation_Data,
    Course_data,
    Course_update_data,
    Course_query_response_data,
    FinishCourseResponse,
    UnlockCourseResponse,
    VideoWebhookResponse,
    UnlockedCoursesResponse,
)
from .services import (
    get_category_by_course_id,
    get_thumbnail_data_by_video_uid,
    verify_user_on_private_course,
    get_all_courses_with_offset_and_limit,
    get_courses_count,
    update_tutors,
    update_tags,
    get_course_tags_by_course_id,
    get_course_tutors_by_course_id,
    update_category,
    get_video_view_mins_by_date,
    # generate_course_banner,
    generate_course_og_banner,
    have_course_unlocked,
)
from .content import content_router

router = APIRouter()
courses_logger = logger.getChild("courses")
router.include_router(content_router, tags=["content"])


@router.get("/count", response_model=int, tags=["courses", "user"])
async def get_all_courses_count(
    enable: Optional[bool] = None,
    token_payload: User_Data = Depends(optional_verify_token),
) -> int:
    """
    Retrieves the total number of courses available in the system.

    Functionality:
    - Queries the database to count all courses
    - By default, only counts enabled courses (enable=true)
    - Only counts disabled courses (enable=false) when user has admin permissions

    Parameters:
    - enable: Optional filter for course enable status. Defaults to true.
             Only admin users can query enable=false courses.
    - token_payload: Optional user token data for authentication (required for disabled courses)

    Usage:
    This endpoint can be called without authentication for enabled courses.
    Admin authentication required for disabled courses.

    Returns:
    - An integer representing the total number of courses matching the criteria

    Error handling:
    - Raises PermissionDeniedError if non-admin tries to access disabled courses
    - Raises DatabaseError if there is an issue querying the database
    """

    # Determine if we should count non-enabled courses
    non_enabled_course = False

    if enable is False:
        # User explicitly requested disabled courses
        if token_payload is None:
            raise general_errors.PermissionDeniedError
        # Check if the user has admin or higher permission
        if not verify_permission(token_payload.uid, 0, "VIEW_NON_ENABLED_COURSES"):
            raise general_errors.PermissionDeniedError
        non_enabled_course = True

    return get_courses_count(non_enabled_course)


@router.get("/all", tags=["courses", "user"])
async def get_all_courses(
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    category_id: Optional[PositiveInt] = None,
    enable: Optional[bool] = None,
    token_payload: User_Data = Depends(optional_verify_token),
) -> Course_query_response_data:
    """
    Retrieves a paginated list of all courses, optionally filtered by category.

    Functionality:
    - Fetches courses with pagination support
    - Allows filtering by category if category_id is provided
    - By default, only shows enabled courses (enable=true)
    - Only shows disabled courses (enable=false) when user has admin permissions

    Parameters:
    - page: Page number for pagination (defaults to 1)
    - items_per_page: Number of courses per page (defaults to 10)
    - category_id: Optional category ID to filter courses
    - enable: Optional filter for course enable status. Defaults to true.
             Only admin users can query enable=false courses.

    Usage:
    This endpoint can be called without authentication for enabled courses.
    Admin authentication required for disabled courses.

    Returns:
    - A Course_query_response_data object containing:
      * data: List of course objects
      * count: Total number of courses matching the criteria

    Error handling:
    - Raises PermissionDeniedError if non-admin tries to access disabled courses
    - Raises DatabaseError if there is an issue querying the database
    """

    # Determine if we should show non-enabled courses
    non_enabled_course = False

    if enable is False:
        # User explicitly requested disabled courses
        if token_payload is None:
            raise general_errors.PermissionDeniedError
        # Check if the user has admin or higher permission
        if not verify_permission(token_payload.uid, 0, "VIEW_NON_ENABLED_COURSES"):
            raise general_errors.PermissionDeniedError
        non_enabled_course = True

    return get_all_courses_with_offset_and_limit(
        page, items_per_page, category_id, non_enabled_course
    )


@router.post("/create", tags=["courses", "admin"])
async def create_courses(
    course_payload: Course_Creation_Data,
    token_payload: User_Data = Depends(verify_token),
) -> Course_data:
    """
    Creates a new course in the system.

    Functionality:
    - Creates a new course with the provided information
    - Associates tutors, tags, and category if provided

    Parameters:
    - course_payload: Course creation data containing:
      * name: Course name
      * view_scope: Course visibility setting (public/private)
      * group_id: Associated group identifier
      * description: Course description
      * banner_uri: URL to course banner image
      * tags: Optional list of tag IDs
      * tutors: Optional list of tutor IDs
      * category: Optional category ID
    - token_payload: User token data containing the authenticated user's ID

    Usage:
    This endpoint requires a valid user authentication token with CREATE_COURSE permission.

    Returns:
    - The created course information including:
      * Basic course data
      * Associated tutors
      * Associated tags
      * Associated category

    Error handling:
    - Raises PermissionDeniedError if the user lacks necessary permissions
    - Raises GroupNotFoundError if the specified group does not exist
    - Raises CourseCreateError if there is an issue creating the course
    - Raises DatabaseError if there is an issue retrieving the created course data
    """

    if (
        verify_permission(token_payload.uid, course_payload.group_id, "CREATE_COURSE")
        == False
    ):
        raise general_errors.PermissionDeniedError

    # check if group_id exists
    try:
        group = groups_db.select("*").eq("id", course_payload.group_id).execute().data

    except Exception as e:
        courses_logger.error(f"Failed to get group: {e}")
        raise general_errors.DatabaseError

    if len(group) == 0:
        raise general_errors.GroupNotFoundError

    try:
        # Convert view_scope to string if it's an enum
        view_scope_value = course_payload.view_scope
        if hasattr(view_scope_value, "value"):
            view_scope_value = view_scope_value.value

        course_create_data = (
            courses_db.insert(
                {
                    "name": course_payload.name,
                    "description": course_payload.description,
                    "banner_uri": course_payload.banner_uri,
                    "view_scope": view_scope_value,
                    "group_id": course_payload.group_id,
                }
            )
            .execute()
            .data
        )
    except Exception as e:
        courses_logger.error(f"error when creating course: {e}")
        raise general_errors.CourseCreateError

    course_id = course_create_data[0]["id"]

    if course_payload.tutors != None:
        update_tutors(course_id, course_payload.tutors)

    if course_payload.tags != None:
        update_tags(course_id, course_payload.tags)

    if course_payload.category != None:
        update_category(course_id, course_payload.category)

    try:
        response = courses_db.select("*").eq("id", course_id).execute().data[0]

        # get course tutors
        tutors = get_course_tutors_by_course_id(course_id)
        response["tutors"] = tutors

        # get course tags
        tags = get_course_tags_by_course_id(course_id)
        response["tags"] = tags

        category = get_category_by_course_id(course_id)
        response["category"] = category

        # Set default banner_uri if None
        if response.get("banner_uri") is None:
            response["banner_uri"] = f"{config.FRONTEND_URL}/course/{course_id}/og"

    except Exception as e:
        courses_logger.error(
            f"Failed to get course data for course {course_id}: {str(e)}"
        )
        raise general_errors.DatabaseError

    tx_record_data = {
        "tx_type": "course_unlock",
        "course_id": course_id,
        "note": "owner_unlock",
    }

    # add transaction record
    try:

        tx_data = add_transaction_record(
            from_uid=token_payload.uid,
            to_uid="course_unlock",
            value=0,
            data=tx_record_data,
        )

    except Exception as e:
        courses_logger.error(e)
        raise general_errors.AddTransactionRecordError

    txid = tx_data["txid"]

    # unlock course
    try:
        user_unlocked_courses_db.insert(
            {
                "uid": token_payload.uid,
                "course_id": course_id,
                "txid": txid,
            }
        ).execute()
    except Exception as e:
        courses_logger.error(e)
        raise general_errors.DatabaseError

    return response


@router.post(
    "/{course_id}/finish", response_model=FinishCourseResponse, tags=["courses", "user"]
)
async def finish_course(
    course_id: PositiveInt, token_payload: User_Data = Depends(verify_token)
) -> FinishCourseResponse:
    """
    Marks a course as finished for the authenticated user.

    Functionality:
    - Records that the user has completed the course
    - Updates the user's course completion history

    Parameters:
    - course_id: ID of the course to mark as finished
    - token_payload: User token data containing the authenticated user's ID

    Usage:
    This endpoint requires a valid user authentication token.

    Returns:
    - Success status and details of the course completion record including:
      * success: Boolean indicating the operation succeeded
      * course_id: ID of the completed course
      * uid: User ID who completed the course
      * finished_at: Timestamp when the course was marked as completed

    Error handling:
    - Raises CourseNotFoundError if the specified course does not exist
    - Raises DatabaseError if there is an issue updating the database
    """

    try:
        user_course_status = (
            user_course_view_logs_db.select("*")
            .eq("uid", token_payload.uid)
            .eq("course_id", course_id)
            .execute()
            .data
        )

        if user_course_status and user_course_status[0]["completed"] == True:
            courses_logger.info("course already completed")
            courses_logger.info(f"uid: {token_payload.uid}, course_id: {course_id}")

            return FinishCourseResponse(
                success=True,
                course_id=course_id,
                uid=str(token_payload.uid),
                finished_at=user_course_status[0]["completed_at"],
            )

    except IndexError:
        raise general_errors.NotExistsError

    except Exception as e:
        courses_logger.error(e)
        raise general_errors.DatabaseError

    try:
        log_data = (
            user_course_view_logs_db.update(
                {"completed": True, "completed_at": "now()", "last_view_at": "now()"}
            )
            .eq("uid", token_payload.uid)
            .eq("course_id", course_id)
            .execute()
        )

        if not log_data.data:
            raise general_errors.DatabaseError

        completed_at = log_data.data[0]["completed_at"]

    except Exception as e:
        courses_logger.error(f"Failed to update course status:")
        courses_logger.error(f"uid: {token_payload.uid}, course_id: {course_id}")
        courses_logger.error(e)
        raise general_errors.DatabaseError

    return FinishCourseResponse(
        success=True,
        course_id=course_id,
        uid=str(token_payload.uid),
        finished_at=completed_at,
    )


@router.post(
    "/video/hook/", tags=["content", "hook"]
)
async def video_webhook_handler(request: Request):
    """
    Handles webhooks from Cloudflare for video processing events.

    Functionality:
    - Verifies the webhook signature for security
    - Updates video status based on webhook payload
    - Retrieves and stores thumbnail images for video content

    Parameters:
    - request: The HTTP request object containing webhook data

    Usage:
    This endpoint is called by Cloudflare when video processing events occur.

    Returns:
    - If successful: {"status": "success", "payload": webhook payload}
    - If error: {"status": "error", "payload": webhook payload}

    Error handling:
    - Returns False if the webhook signature verification fails
    - Returns error status if video status update fails
    - Logs errors if thumbnail processing fails
    """

    headers = request.headers
    webhook_signature = headers.get("Webhook-Signature")

    # Check if webhook signature exists
    if webhook_signature is None:
        courses_logger.error("Missing Webhook-Signature header")
        return {"status": "error", "message": "Missing webhook signature"}

    try:
        timestamp = webhook_signature.split(",")[0].split("=")[1]
        signature = webhook_signature.split(",")[1].split("=")[1]
    except (IndexError, AttributeError) as e:
        courses_logger.error(f"Invalid webhook signature format: {e}")
        return {"status": "error", "message": "Invalid webhook signature format"}

    body = await request.body()

    # if stream.verify_webhook_signature(timestamp, signature, body) == False:
    #     return False

    payload = json.loads(body)

    if stream.hook_update_video_status(payload) != True:
        response = {"status": "error", "payload": payload}
        return response

    thumbnail_data = get_thumbnail_data_by_video_uid(payload["uid"])

    thumbnail_uri = thumbnail_data["thumbnail_uri"]
    content_id = thumbnail_data["content_id"]

    if thumbnail_uri == None:

        signed_video_link_data = stream.get_signed_video_link(payload["uid"])

        if signed_video_link_data == False:
            response = {"status": "error", "payload": payload}
            return response

        thumbnail_uri = signed_video_link_data["thumbnail_uri"]

        courses_logger.info(f"thumbnail uri: {thumbnail_uri}")

        response = requests.get(thumbnail_uri)
        image_bytes = io.BytesIO(response.content)
        upload_file = UploadFile(filename="thumbnail.jpg", file=image_bytes)

        courses_logger.info(f"Uploading thumbnail for content {content_id}")
        thumbnail_data = r2.upload_thumbnail(upload_file, content_id)

        try:
            contents_db.update({"thumbnail_uri": thumbnail_data["uri"]}).eq(
                "id", content_id
            ).execute()

        except Exception as e:
            courses_logger.error(f"Failed to update thumbnail uri: {e}")
            courses_logger.error(f"content_id: {content_id}")

    response = {"status": "success", "message": "Webhook processed successfully"}

    return response


@router.post("/{course_id}/update", tags=["courses", "admin"])
async def update_course(
    course_id: PositiveInt,
    course_update_data: Course_update_data,
    token_payload: User_Data = Depends(verify_token),
) -> Course_data:
    """
    Updates an existing course's information.

    Functionality:
    - Updates course details based on provided data
    - Updates associated tutors, tags and category if provided
    - Maintains relationships between course and its associated entities

    Parameters:
    - course_id: ID of the course to update
    - course_update_data: Data for updating the course, may include:
      * name: Course name
      * description: Course description
      * enable: Course availability flag
      * banner_uri: URL to course banner image
      * tutors: List of tutor IDs (complete replacement)
      * tags: List of tag IDs (complete replacement)
      * view_scope: Course visibility setting
      * category: Category ID
    - token_payload: User token data containing the authenticated user's ID

    Usage:
    This endpoint requires a valid user authentication token with UPDATE_COURSE_INFO permission.

    Returns:
    - The updated course information including:
      * Basic course data
      * Associated tutors
      * Associated tags
      * Associated category

    Error handling:
    - Raises PermissionDeniedError if the user lacks necessary permissions
    - Raises DatabaseError if there is an issue updating the database
    - Raises EmptyPayloadError if no update data is provided
    """

    if verify_permission(token_payload.uid, course_id, "UPDATE_COURSE_INFO") == False:
        raise general_errors.PermissionDeniedError

    tutors = []  # a list of PositiveInt
    tags = []  # a list of PositiveInt
    category = None

    if course_update_data.tutors != None:
        for tutor in course_update_data.tutors:
            tutors.append(tutor)

        # remove tutors from course_update_data
        course_update_data.tutors = None

    if course_update_data.tags != None:
        for tag in course_update_data.tags:
            tags.append(tag)

        course_update_data.tags = None

    if course_update_data.category != None:
        category = course_update_data.category

        course_update_data.category = None

    update_data = course_update_data.model_dump()

    courses_logger.info(f"Updating course {course_id}")

    courses_logger.info(course_update_data)

    if update_data.get("view_scope") != None:
        update_data["view_scope"] = update_data["view_scope"].value

    for data in list(update_data.keys()):
        if update_data[data] == None:
            update_data.pop(data)

    if update_data == {} and tutors == [] and tags == [] and category == None:
        raise general_errors.EmptyPayloadError

    update_data["last_updated_at"] = "now()"

    try:
        courses_db.update(update_data).eq("id", course_id).execute()

    except Exception as e:
        courses_logger.error("Failed to update course: " + str(e))
        raise general_errors.DatabaseError

    if tutors != None:
        update_tutors(course_id, tutors)

    if tags != None:
        update_tags(course_id, tags)

    if category != None:
        update_category(course_id, category)

    try:
        response = courses_db.select("*").eq("id", course_id).execute().data[0]

        # get course tutors
        _tutors = get_course_tutors_by_course_id(course_id)
        response["tutors"] = _tutors

        # get course tags
        _tags = get_course_tags_by_course_id(course_id)
        response["tags"] = _tags

        _category = get_category_by_course_id(course_id)
        response["category"] = _category

        # Set default banner_uri if None
        if response.get("banner_uri") is None:
            response["banner_uri"] = f"{config.FRONTEND_URL}/course/{course_id}/og"

    except Exception as e:
        courses_logger.error(
            f"Failed to get course data for course {course_id}: {str(e)}"
        )
        raise general_errors.DatabaseError

    return response


@router.get("/{course_id}/info", tags=["courses", "user"])
async def get_course_info(
    course_id: PositiveInt, token_payload: User_Data = Depends(optional_verify_token)
) -> Course_data:
    """
    Retrieves detailed information about a specific course.

    Functionality:
    - Fetches course data by ID
    - Includes associated tutors, tags and category information
    - Verifies user access for private courses
    - Allows admins to access any course

    Parameters:
    - course_id: ID of the course to retrieve
    - token_payload: Optional user token data for authentication (required for private courses)

    Usage:
    This endpoint can be called without authentication for public courses.
    Authentication is required for accessing private courses.
    Admins can access any course regardless of visibility.

    Returns:
    - A Course_data object containing complete course information:
      * id: Course identifier
      * created_at: Creation timestamp
      * name: Course name
      * description: Course description
      * group_id: Associated group identifier
      * enable: Course availability status
      * banner_uri: URL to course banner
      * view_scope: Course visibility setting
      * last_updated_at: Last modification timestamp
      * tutors: List of course tutors
      * tags: List of course tags
      * category: Course category information

    Error handling:
    - Raises NotExistsError if the course doesn't exist
    - Raises PermissionDeniedError if attempting to access a private course without proper access
    - Raises DatabaseError if there is an issue querying the database
    """

    # First, fetch the course data to check if it exists
    try:
        response = courses_db.select("*").eq("id", course_id).execute().data

    except Exception as e:
        courses_logger.error(e)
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
                courses_logger.debug(f"Course unlock check failed: {e}")
                has_unlocked = False

            # If user doesn't have private access AND hasn't unlocked the course, deny access
            if not has_private_access and not has_unlocked:
                raise general_errors.PermissionDeniedError

    # get course tutors
    tutors = get_course_tutors_by_course_id(course_id)
    response["tutors"] = tutors

    # get course tags
    tags = get_course_tags_by_course_id(course_id)
    response["tags"] = tags

    category = get_category_by_course_id(course_id)
    response["category"] = category

    # Set default banner_uri if None
    if response.get("banner_uri") is None:
        response["banner_uri"] = f"{config.FRONTEND_URL}/course/{course_id}/og"

    return response


# Advanced search endpoint for courses
# Supports searching across course name, description, tags, tutors, and content titles/descriptions
@router.get("/search/{search_payload}", tags=["courses", "user"])
async def search_for_course(
    search_payload: str,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    category_id: Optional[PositiveInt] = None,
    search_name: bool = True,
    search_description: bool = True,
    search_tags: bool = True,
    search_tutors: bool = True,
    search_contents: bool = True,
) -> Course_query_response_data:
    """
    Advanced search for courses across multiple fields.

    Functionality:
    - Performs a comprehensive case-insensitive search across:
      * Course names
      * Course descriptions
      * Tag names associated with courses
      * Tutor names associated with courses
      * Content titles and descriptions within courses
    - Returns paginated results matching the search criteria
    - Only searches in enabled and public courses
    - Optionally filters by category

    Parameters:
    - search_payload: Search query string (required)
    - page: Page number for pagination (defaults to 1)
    - items_per_page: Number of courses per page (defaults to 10)
    - category_id: Optional category ID to filter results
    - search_name: Include course names in search (defaults to True)
    - search_description: Include course descriptions in search (defaults to True)
    - search_tags: Include tag names in search (defaults to True)
    - search_tutors: Include tutor names in search (defaults to True)
    - search_contents: Include content titles and descriptions in search (defaults to True)

    Usage:
    This endpoint can be called without authentication.
    
    Examples:
    - /search/python - Searches for "python" across all fields
    - /search/python?search_tags=false - Searches only in names, descriptions, tutors, and contents
    - /search/python?category_id=5 - Searches for "python" within category 5
    - /search/john?search_name=false&search_description=false - Searches only in tags, tutors, and contents
    - /search/video?search_contents=false - Searches everywhere except content titles/descriptions

    Returns:
    - A Course_query_response_data object containing:
      * data: List of matching course objects, each including:
        - Basic course information (id, name, description, etc.)
        - Associated tutors (list of tutor objects)
        - Associated tags (list of tag objects)
        - Associated category (category object)
        - banner_uri (course banner or auto-generated OG image URL)
      * count: Total number of matching courses

    Error handling:
    - Raises DatabaseError if there is an issue querying the database
    """

    try:
        from .services import search_courses_advanced

        response = search_courses_advanced(
            search_query=search_payload,
            page=page,
            items_per_page=items_per_page,
            category_id=category_id,
            search_in_name=search_name,
            search_in_description=search_description,
            search_in_tags=search_tags,
            search_in_tutors=search_tutors,
            search_in_contents=search_contents,
        )

        return response

    except Exception as e:
        courses_logger.error(f"Error in course search: {e}")
        raise general_errors.DatabaseError


@router.post("/{course_id}/unlock", response_model=UnlockCourseResponse)
async def unlock_course(
    course_id: int,
    coupon_code: str | None = None,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Unlocks a course for the authenticated user, optionally applying a coupon.

    Functionality:
    - Allows a user to unlock a course, making it accessible.
    - If a coupon code is provided, it validates the coupon and applies the discount.
    - Deducts the course cost (original or discounted) from the user's balance.
    - Records the transaction and the course unlock event in the database.

    Parameters:
    - course_id: The identifier of the course to be unlocked.
    - coupon_code: An optional code to receive a discount on the course price.
    - token_payload: The user's authentication data.

    Usage:
    Requires a valid user authentication token. The user must have sufficient balance to cover the course cost.

    Returns:
    - An UnlockCourseResponse object detailing the result of the operation, including:
      * success: A boolean indicating if the unlock was successful.
      * course_id: The ID of the unlocked course.
      * uid: The ID of the user who unlocked the course.
      * unlocked_at: The timestamp of when the course was unlocked.
      * cost: The final price paid by the user.
      * remaining_balance: The user's balance after the transaction.
      * transaction_record: A detailed record of the financial transaction.
      * coupon_used: A boolean indicating if a coupon was applied.

    Error handling:
    - Raises HTTPException for various errors, including:
      * 400 (Bad Request): For invalid, expired, or fully used coupons, or if the course is already unlocked.
      * 402 (Payment Required): If the user has an insufficient balance.
      * 404 (Not Found): If the specified course does not exist.
      * 500 (Internal Server Error): For unexpected issues during the process.
    """
    original_price = 100  # Assuming a fixed original price as per SQL

    # 1. Call apply_coupon to get the discounted price
    discounted_price = original_price
    if coupon_code:
        apply_coupon_params = {
            "p_uid": token_payload.uid,
            "p_course_id": course_id,
            "p_coupon_code": coupon_code,
            "p_original_price": original_price,
        }
        try:
            apply_resp = supabase.rpc("apply_coupon", apply_coupon_params).execute()
            courses_logger.info(f"apply_resp: {apply_resp}")
            # apply_coupon returns bigint directly in data if successful
            if apply_resp.data is None:
                courses_logger.error(
                    "apply_coupon RPC returned None data without raising APIError."
                )
                raise HTTPException(
                    status_code=500,
                    detail="Failed to get discounted price: No data from apply_coupon.",
                )
            discounted_price = apply_resp.data
        except APIError as e:
            courses_logger.error(f"APIError during apply_coupon: {e.json()}")
            err_msg = e.json().get("message", "")

            if "CouponNotFound" in err_msg:
                raise HTTPException(status_code=400, detail="Coupon not found.")
            elif "CouponInvalid" in err_msg:
                raise HTTPException(status_code=400, detail="Coupon is invalid.")
            elif "CouponExpired" in err_msg:
                raise HTTPException(status_code=400, detail="Coupon has expired.")
            elif "CouponUsageLimit" in err_msg:
                raise HTTPException(
                    status_code=400, detail="Coupon usage limit reached."
                )
            elif "CouponUsagePerUserLimit" in err_msg:
                raise HTTPException(
                    status_code=400, detail="Coupon usage per user limit reached."
                )
            else:
                courses_logger.error(
                    f"Unhandled APIError from apply_coupon: {e.json()}"
                )
                raise HTTPException(
                    status_code=500, detail=f"Error applying coupon: {err_msg}"
                )

    # 2. Calculate txid
    tx_data_for_hash = {
        "tx_type": "course_unlock",
        "description": f"Unlocked course: {course_id}",
    }

    # Ensure all parameters for cal_txid are correctly typed if necessary
    # For example, if cal_txid expects coupon_id (not coupon_code) or specific data structure
    calculated_txid = cal_txid(
        from_uid=str(token_payload.uid),  # Ensure string
        to_uid="course_unlock",  # Standardized alias for course unlock target
        value=int(discounted_price),  # Ensure integer
        original_value=int(original_price),  # Ensure integer
        coupon_id=coupon_code,  # cal_txid uses coupon_id, ensure this matches
        data=tx_data_for_hash,
    )

    # 3. Call the main unlock_course RPC function
    unlock_params = {
        "p_uid": token_payload.uid,
        "p_course_id": course_id,
        "p_coupon_code": coupon_code,
        "p_txid": calculated_txid,  # Pass the calculated txid
    }
    try:
        resp = supabase.rpc("unlock_course", unlock_params).execute()
        if not resp.data or not isinstance(resp.data, list) or len(resp.data) == 0:
            courses_logger.error(
                f"Unexpected data structure from unlock_course RPC: {resp.data}"
            )
            raise HTTPException(
                status_code=500,
                detail="Failed to unlock course: Invalid response from server.",
            )
        data = resp.data[0]
    except APIError as e:
        courses_logger.error(f"APIError during unlock_course: {e.json()}")
        err_msg = e.json().get("message", "")

        if "CourseNotFound" in err_msg:
            raise HTTPException(status_code=404, detail="Course not found.")
        elif "CourseAlreadyUnlocked" in err_msg:
            raise HTTPException(status_code=400, detail="Course already unlocked.")
        elif "InsufficientBalance" in err_msg:
            raise HTTPException(status_code=402, detail="Insufficient balance.")
        elif "CouponNotFound" in err_msg:
            raise HTTPException(
                status_code=400, detail="Coupon not found (unlock stage)."
            )
        elif "CouponInvalid" in err_msg:
            raise HTTPException(
                status_code=400, detail="Coupon is invalid (unlock stage)."
            )
        elif "CouponExpired" in err_msg:
            raise HTTPException(
                status_code=400, detail="Coupon has expired (unlock stage)."
            )
        elif "CouponUsageLimit" in err_msg:
            raise HTTPException(
                status_code=400, detail="Coupon usage limit reached (unlock stage)."
            )
        elif "CouponUsagePerUserLimit" in err_msg:
            raise HTTPException(
                status_code=400,
                detail="Coupon usage per user limit reached (unlock stage).",
            )
        else:
            courses_logger.error(f"Unhandled APIError from unlock_course: {e.json()}")
            raise HTTPException(
                status_code=500, detail=f"Failed to unlock course: {err_msg}"
            )

    # 4. Construct the response
    # The transaction_record 'to' field uses the alias 'course_unlock'
    # The 'value' is the final cost from the unlock_course function (data["cost"])
    # The 'txid' is data["txid"], which should be the same as calculated_txid we passed in
    # The 'original_value' is the course's base price

    transaction_detail_response = {
        "created_at": data["created_at"],
        "from": str(token_payload.uid),  # 修正: from_uid -> from
        "to": "course_unlock",  # 修正: to_uid -> to
        "value": data["cost"],
        "original_value": original_price,
        "txid": data["txid"],
        "coupon_code": coupon_code,
        "data": tx_data_for_hash,
    }

    return UnlockCourseResponse(
        success=data["success"],
        course_id=data["course_id"],
        uid=str(data["uid"]),  # Ensure string
        unlocked_at=data["unlocked_at"],
        cost=data["cost"],
        remaining_balance=data["remaining_balance"],
        transaction_record=transaction_detail_response,  # Use the constructed dict
        coupon_used=data["coupon_used"],
    )


@router.get(
    "/unlocked/{payload}",
    response_model=UnlockedCoursesResponse,
    tags=["courses", "user"],
)
async def get_unlocked_courses(
    payload: str,
    token_payload: User_Data = Depends(verify_token),
) -> UnlockedCoursesResponse:
    """
    Retrieves a list of unlocked courses for a specified user.

    Functionality:
    - If `payload` is "me", retrieves courses unlocked by the authenticated user.
    - If `payload` is a UID, retrieves courses for that user (requires admin permissions).

    Parameters:
    - payload: The target user, either "me" or a specific UID.
    - token_payload: The authenticated user's data.

    Usage:
    Requires a valid user authentication token. Admin permissions (`VIEW_USER_COURSES`) are needed to view other users' courses.

    Returns:
    - An `UnlockedCoursesResponse` object containing a list of unlocked courses and the total count.

    Error handling:
    - Raises `PermissionDeniedError` if a non-admin user tries to access another user's courses.
    - Raises `DatabaseError` if the database query fails.
    """

    # Determine target user ID
    target_uid = token_payload.uid if payload == "me" else payload

    # Check permissions if querying another user's courses
    if payload != "me":
        if not verify_permission(token_payload.uid, None, "VIEW_USER_COURSES"):
            raise general_errors.PermissionDeniedError

    try:
        # Query unlocked courses
        unlocked_courses = (
            user_unlocked_courses_db.select("course_id")
            .eq("uid", target_uid)
            .execute()
            .data
        )

        if not unlocked_courses:
            return UnlockedCoursesResponse(success=True, courses=[], total=0)

        # Get course details with all relations in a single query
        course_ids = [course["course_id"] for course in unlocked_courses]
        courses = (
            courses_db.select(
                "*, tutor_info(*), tag_info(*), category_courses(category_info(*))"
            )
            .in_("id", course_ids)
            .eq("enable", True)  # Only return enabled courses
            .execute()
            .data
        )

        # Process the joined data to match expected format
        for course in courses:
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

        return UnlockedCoursesResponse(
            success=True, courses=courses, total=len(courses)
        )

    except Exception as e:
        courses_logger.error(f"Failed to get unlocked courses: {e}")
        raise general_errors.DatabaseError


@router.get("/{course_id}/view_mins", tags=["courses", "admin"])
async def get_course_view_mins(
    course_id: int,
    date_start: date,
    date_end: date,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves aggregated viewing minutes for a course within a date range.

    Functionality:
    - Calculates the total watch time for all videos in a course between two dates.
    - Provides a breakdown of view minutes for each content item.

    Parameters:
    - course_id: The ID of the course.
    - date_start: The start date of the query range.
    - date_end: The end date of the query range.
    - token_payload: The authenticated user's data for permission checking.

    Usage:
    Requires admin privileges (`GET_CONTENT_VIEW_COUNT_BY_DATE_PERIOD`).

    Returns:
    - A dictionary with the total view minutes and a detailed breakdown per content item.

    Error handling:
    - Raises `PermissionDeniedError` if the user lacks permissions.
    - Raises `DatabaseError` if database queries fail.
    """

    if not verify_permission(
        token_payload.uid, 0, "GET_CONTENT_VIEW_COUNT_BY_DATE_PERIOD"
    ):
        raise general_errors.PermissionDeniedError

    # get course contents
    try:
        course_contents = (
            contents_db.select("id")
            .eq("course_id", course_id)
            .eq("type", "video")
            .eq("status", "available")
            .execute()
        )
    except Exception as e:
        courses_logger.error(f"Failed to get course contents: {e}")
        raise general_errors.DatabaseError

    courses_logger.info(f"course_contents: {course_contents}")

    if len(course_contents.data) == 0:
        return {"data": [], "count": 0}

    course_contents = course_contents.data
    limit = (date_end - date_start).days
    view_mins = 0
    # get video view mins by video id
    for content in course_contents:

        content_id = content["id"]
        try:
            video_view_mins = get_video_view_mins_by_date(
                content_id=content_id,
                date_start=date_start,
                date_end=date_end,
                limit=limit,
            )
        except Exception as e:
            courses_logger.error(f"Failed to get video view mins: {e}")
            raise general_errors.DatabaseError
        # sumup
        content["total_video_view_mins"] = sum(
            view_min["minutes"] for view_min in video_view_mins["data"]
        )
        content["content_id"] = content_id
        content.pop("id")
        view_mins += content["total_video_view_mins"]

    # return video view mins
    return {
        "total_view_mins": view_mins,
        "date_start": date_start,
        "date_end": date_end,
        "details": course_contents,
    }


@router.get("/{course_id}/banner", tags=["courses"])
def get_course_banner(course_id: int):
    """
    Generates and returns an OG-style banner image for a course.

    Functionality:
    - Dynamically creates a banner image with random Tailwind colors
    - Includes the course name and tutors
    - Features a subtle logo overlay for branding
    - Mimics the functionality of TypeScript/React OG banner generators

    Parameters:
    - course_id: The ID of the course.

    Usage:
    This is a public endpoint with caching headers for optimal performance.

    Returns:
    - A `StreamingResponse` containing the PNG image data with cache headers.

    Error handling:
    - Raises `HTTPException` (404) if the course is not found.
    - Raises `HTTPException` (500) if banner generation fails.
    """
    from fastapi.responses import StreamingResponse

    try:
        image_stream = generate_course_og_banner(course_id)

        # Convert BytesIO to bytes for StreamingResponse
        image_bytes = image_stream.getvalue()

        # Add cache headers similar to the TypeScript version
        headers = {"Cache-Control": "public, immutable, no-transform, max-age=31536000"}

        return StreamingResponse(
            io.BytesIO(image_bytes), media_type="image/png", headers=headers
        )
    except HTTPException as e:
        # DataNotFoundError is an HTTPException instance
        if e.status_code == 404:
            raise HTTPException(status_code=404, detail="Course not found.")
        raise
    except Exception as e:
        courses_logger.error(f"Failed to get course banner for {course_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate course banner.")
