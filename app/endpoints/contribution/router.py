import jwt
import re
import os
import os.path
import shortuuid
import tempfile
from time import sleep
from uuid import UUID
from datetime import datetime, timedelta, timezone
from typing import Literal, Union, Optional, List

from fastapi import (
    APIRouter,
    Depends,
    UploadFile,
    HTTPException,
    Body,
    BackgroundTasks,
    Query,
)
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import PositiveInt
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload

from app.utils.gdrive import (
    create_shared_folder,
    get_gdrive_service,
    upload_file_to_gdrive,
)
from app.utils.access.schemas import User_Data
from app.utils.access import verify_permission, verify_token
from app.utils.logger import logger
from app.utils.communication.mail import (
    send_approve_notification_email,
    send_file_submitted_email,
    send_submit_approved_email,
    send_submit_finished_email,
    send_submit_rejected_email,
    send_released_email,
)
from app.utils.config import config
from app.utils.supabase import (
    course_contribution_db,
    contribution_mail_address_db,
    courses_db,
    coupon_db,
    group_images_db,
    contents_db,
)
from app.utils import errors as general_errors
from app.utils.errors import *
from app.utils.cloudflare.r2 import upload_photo_from_stream

from app.endpoints.auth.services import verify_external_token
from app.endpoints.coupon.services import create_coupon
from app.endpoints.coupon.schemas import Coupon_Creation_Data, CouponType
from app.endpoints.courses.schemas import ContractMailingAddressData
from app.endpoints.courses.services import get_contents_count_by_course_id
from app.endpoints.groups.schemas import Group_Creation_Data

from .schemas import (
    File_Submission_Preview_Data,
    File_Submission_Data,
    File_Upload_Data,
    Gdrive_sheet_Data_List,
)
from .services import (
    check_contribution_owner,
    create_group,
    disable_google_drive_folder_edit_permission,
    get_gdrive_folder_id,
    get_gdrive_submission_preview,
    download_google_drive_file,
    update_google_sheet_data,
    upload_to_cloudflare_stream,
    get_gdrive_file_metadata_from_submission,
    create_upload_task,
    get_banner,
    _download_gdrive_file_to_memory,
    clean_gdrive_data,
    create_group_and_course,
    create_course_for_contribution,
    process_banners_and_uploads,
    generate_and_upload_banner,
    invalidate_thumbnail_cache,
    CONTRACT_STATUS_RESTRICTED_STATES,
    _normalize_contract_status_value,
    _determine_contract_status,
    _build_contract_status_clause,
)

router = APIRouter()
contribution_logger = logger.getChild("contribution")

# Mapping from internal field names to the questions asked in the form.
# This is used to parse the incoming webhook from the form provider.
question_to_db_mapping = {
    "course_name": "要投稿的課程名稱是甚麼？",
    "course_description": "請給我們課程簡介！",
    "course_pilot_yt_link": "課程試播集 youtube 鏈結",
    "course_full_length": "整個課程的完整長度是多少？",
    "is_all_finished": "課程已經完全完成了嗎？",
    "is_ai_related": "此課程是和 AI 教學相關的嗎？",
    "course_tutors": "課程講師",
    "syllabus_link": "完整課程大綱",
    "contributor_email": "我們需要你的聯絡方式來跟你聯絡，請提供您的主要聯絡 email!",
    "contributor_name": "請提供您的完整稱呼！",
    "use_ai_tool_question": "這個課程有沒有使用到 AI  工具？",
    "use_ai_tool_list": "用到了甚麼 AI 工具呢？",
    "argeement_original": "我確認此課程為本人（或團隊）原創，或已取得合法授權。若內容涉及抄襲或侵權，本人願負一切法律責任。",
    "argeement_full_finish": "我確認此課程內容已全部製作完成，並非僅有試播集。",
    "argeement_cooperate": "我已詳細閱讀並理解投稿流程與審核標準，並同意若投稿成功，將配合後續的協議簽署與領據提供流程。",
    "channel": "你是從哪𥚃得知投稿的事情呢？",
}

# Google Drive API settings.
# If you modify these scopes, delete the token.json file.
SCOPES = ["https://www.googleapis.com/auth/drive"]
# Replace with the ID of the parent folder where new folders will be created.
PARENT_FOLDER_ID = "1cStpShW0tKG6pbVlMKWdVYPd8emJn2I5"


"""
receive google form contribution data
write to database
send notification to slack
query contribution data with pagination
query contribution data by id
update contribution data status (pending, approved, rejected)
send email to user 



generate google drive folder session upload link -
get and upload google drive file info realtime -
read google sheet data  ++
update google sheet data ++ 
generate contract and available for download ++
notify 冠辰 for contract mailing ++ 
allow 冠辰 for contract upload to google drive ++
disable the edit permission for the google drive folder ++  done
update for better process displaying ++ 
"""


@router.post("/new", tags=["contribution", "user"])
def create_contribution(
    payload: dict,
):
    """
    Handles course contributions submitted via a form.

    Functionality:
    - Receives data from a form, likely from a webhook.
    - Parses the incoming payload to extract contribution data.
    - Maps form answers to the corresponding database schema fields.
    - Inserts a new record into the `course_contribution` table.
    - Sends a confirmation email to the contributor.

    Parameters:
    - payload: A dictionary where keys are form questions and values are lists of answers.

    Usage:
    This endpoint is designed to be used as a webhook target for form submissions. It does not require authentication.

    Returns:
    - A dictionary with a success status and message.

    Error handling:
    - Raises `DatabaseError` if the database insertion fails.
    - Logs errors if the confirmation email fails to send, but does not interrupt the process.
    """
    if payload.get("code") != config.PASSCODE:
        raise InvalidPayloadError

    raw_data = payload

    db_record = {}

    def get_value(key, default=None):
        """Helper function to safely extract values from the raw payload."""
        value = raw_data.get(question_to_db_mapping.get(key), default)
        if isinstance(value, list) and not isinstance(value, str):
            # Handle cases where the value from the form is a list.
            # This can happen with multi-select questions or if the form provider
            # wraps all values in lists. We take the first element for single-value fields.
            return value[0] if value else default
        return value

    db_record["course_name"] = get_value("course_name")
    db_record["course_description"] = get_value("course_description")
    db_record["course_pilot_yt_link"] = get_value("course_pilot_yt_link")
    db_record["course_full_length"] = get_value("course_full_length")
    db_record["syllabus_link"] = get_value("syllabus_link")
    db_record["contributor_name"] = get_value("contributor_name")
    db_record["contributor_email"] = get_value("contributor_email")

    # Boolean conversions
    db_record["is_all_finished"] = (
        get_value("is_all_finished") == "課程已經完全做好了！隨時可以上線！"
    )
    db_record["is_ai_related"] = (
        get_value("is_ai_related") == "我的課程是 AI 相關的教學！"
    )
    db_record["argeement_original"] = get_value("argeement_original") == "我確認。"
    db_record["argeement_full_finish"] = (
        get_value("argeement_full_finish") == "我確認。"
    )
    db_record["argeement_cooperate"] = get_value("argeement_cooperate") == "我同意。"

    # JSONB fields
    # Parse tutor data from a single string into a list of objects.
    tutors_raw = get_value("course_tutors", "")
    tutors_list = []
    if tutors_raw:
        for line in tutors_raw.strip().split("\n"):
            parts = re.split(r"[|｜]", line, 1)
            if len(parts) == 2:
                tutors_list.append(
                    {"name": parts[0].strip(), "description": parts[1].strip()}
                )
    db_record["course_tutor"] = tutors_list

    if get_value("use_ai_tool_question") == "有！":
        ai_tools_raw = raw_data.get(question_to_db_mapping["use_ai_tool_list"], [])
        # The input for multi-select questions can be a list of lists or a list of strings.
        # This handles both cases to create a single flat list of tools.
        flattened_tools = []
        for item in ai_tools_raw:
            if isinstance(item, list):
                flattened_tools.extend(item)
            else:
                flattened_tools.append(item)
        db_record["use_ai_tool"] = flattened_tools
    else:
        db_record["use_ai_tool"] = []

    # use shortuuid for contribution_uid
    db_record["contribution_uid"] = str(shortuuid.uuid())

    try:
        coupon_code = shortuuid.random(length=5).upper()
        coupon_data = Coupon_Creation_Data(
            coupon_code=coupon_code,
            name=f"Contribution Reward for {db_record['contributor_name']}",
            description=f"Coupon for course contribution: {db_record['course_name']}",
            coupon_type=CouponType.full_order,
            amount=1,
            max_usage=1,
            per_user_limit=1,
            created_by=config.GLOBAL_ADMIN_UID,
            valid_from=datetime.now(),
            valid_until=datetime.now() + timedelta(days=365),
        )
        create_coupon(coupon_data)
    except Exception as e:
        contribution_logger.error(
            f"Failed to create coupon for contribution {db_record['contribution_uid']}: {e}"
        )
        coupon_code = ""

    try:
        inserted_data = course_contribution_db.insert(db_record).execute()
        if not inserted_data.data:
            raise Exception("Insert returned no data")
    except Exception as e:
        contribution_logger.error(f"Failed to insert contribution data: {e}")
        raise general_errors.DatabaseError

    # Send notifications
    contributor_name = db_record["contributor_name"]
    contributor_email = db_record["contributor_email"]
    course_name = db_record["course_name"]

    email_sent = send_submit_finished_email(
        contribution_uid=db_record["contribution_uid"], coupon_code=coupon_code
    )
    if not email_sent:
        contribution_logger.error(
            f"Failed to send submit finished email to {contributor_email}"
        )

    return {"status": "success", "message": "Contribution received."}
@router.get("/{contribution_payload}", tags=["contribution", "admin"])
def get_contributions(
    contribution_payload: str,
    page: PositiveInt = 1,
    items_per_page: PositiveInt = 10,
    token_payload: User_Data = Depends(verify_token),
    status: Optional[
        str
    ] = None,  # pending, approved, rejected, error - can be comma-separated for multiple values
    contract_status: Optional[str] = None,  # not_generated, generated, signed, none
    query_type: Literal["none", "or"] = Query("none"),
):
    """
    Retrieves contributions, either all with pagination or a specific one by its UID.

    Functionality:
    - Fetches a list of all contributions with pagination if `contribution_payload` is 'all'.
    - Fetches a single contribution if a specific `contribution_uid` is provided.
    - Supports optional filtering by `status` and the derived `contract_status`. Empty values are ignored.
    - Applies OR-combination only when both `status` and `contract_status` filters are supplied.
    - For individual contributions, includes associated mailing address information if available.

    Parameters:
    - contribution_payload: Either 'all' to retrieve all contributions or a specific `contribution_uid`.
    - page: The page number for pagination (default: 1).
    - items_per_page: The number of items per page for pagination (default: 10).
    - status: Optional filter for contribution status. Accepts a single value or comma-separated list (e.g., "pending,approved"); blank entries are ignored.
    - contract_status: Optional filter for derived contract status ("not_generated", "generated", "signed", "none"). Supports multiple comma-separated values; blank entries are ignored.
    - query_type: Controls how `status` and `contract_status` filters are combined. "none" (default) requires all provided filters to match. "or" is only applied when both filters are supplied; otherwise it falls back to "none".

    Usage:
    Permission control:
    - For 'all' contributions: Requires admin privileges with CONTRIBUTION_MANAGEMENT permission.
    - For individual contributions:
        - If contribution is not bonded to an account: Anyone can access
        - If contribution is bonded to an account: Only the bonded user can access
        - Admins with CONTRIBUTION_MANAGEMENT permission can always access

    Returns:
    - If 'all', returns a paginated response object with a list of contributions (with computed contract_status) and a count.
    - If a `contribution_uid` is provided, returns the full data for that contribution, including:
        - All contribution fields
        - mailing_address: Object containing address, postcode, recipient_name, created_at, send_at, and is_mailed (or null if not set)
        - contract_status: Derived contract status based on stored contract links and contribution status.

    Error handling:
    - Raises `HTTPException` with status 400 for an invalid contribution ID format.
    - Raises `DatabaseError` if the database query fails.
    - Raises `DataNotFoundError` if no contribution is found for the given UID.
    - Raises `PermissionDeniedError` if user lacks required permissions.
    - Logs errors for mailing address fetch failures but continues with the main response.
    """

    # Permission control for getting all contributions
    if contribution_payload == "all":
        if not verify_permission(token_payload.uid, 0, "CONTRIBUTION_MANAGEMENT"):
            raise general_errors.PermissionDeniedError

        query = course_contribution_db.select(
            "id, course_name, created_at, status, contribution_uid, contract_signed_pdf_download_link, contract_unsigned_pdf_download_link",
            count="exact",
        ).order("created_at", desc=True)

        status_list: Optional[List[str]] = None
        if status:
            status_list = [s.strip().lower() for s in status.split(",") if s.strip()]
            if not status_list:
                raise InvalidPayloadError

        contract_status_list: Optional[List[str]] = None
        if contract_status:
            parsed_contract_statuses = []
            for status_item in contract_status.split(","):
                if not status_item.strip():
                    continue
                normalized = _normalize_contract_status_value(status_item)
                if not normalized:
                    raise InvalidPayloadError
                parsed_contract_statuses.append(normalized)

            if parsed_contract_statuses:
                contract_status_list = parsed_contract_statuses

        query_type_value = (query_type or "none").lower()
        if query_type_value not in {"none", "or"}:
            raise InvalidPayloadError

        has_status_filters = bool(status_list)
        has_contract_filters = bool(contract_status_list)

        effective_query_type = query_type_value
        if effective_query_type == "or" and not (has_status_filters and has_contract_filters):
            effective_query_type = "none"

        if effective_query_type == "none":
            if has_status_filters:
                if len(status_list) > 1:
                    query = query.in_("status", status_list)
                else:
                    query = query.eq("status", status_list[0])

            if has_contract_filters:
                if len(contract_status_list) == 1:
                    single_contract_status = contract_status_list[0]
                    if single_contract_status == "none":
                        query = query.in_(
                            "status", sorted(CONTRACT_STATUS_RESTRICTED_STATES)
                        )
                    else:
                        if single_contract_status in {
                            "not_generated",
                            "generated",
                            "signed",
                        }:
                            restricted_statuses = ",".join(
                                sorted(CONTRACT_STATUS_RESTRICTED_STATES)
                            )
                            query = query.filter(
                                "status",
                                "not.in",
                                f"({restricted_statuses})",
                            )

                        if single_contract_status == "not_generated":
                            query = query.filter(
                                "contract_signed_pdf_download_link", "is", "null"
                            ).filter(
                                "contract_unsigned_pdf_download_link", "is", "null"
                            )
                        elif single_contract_status == "generated":
                            query = query.filter(
                                "contract_unsigned_pdf_download_link",
                                "not.is",
                                "null",
                            ).filter(
                                "contract_signed_pdf_download_link", "is", "null"
                            )
                        elif single_contract_status == "signed":
                            query = query.filter(
                                "contract_unsigned_pdf_download_link",
                                "not.is",
                                "null",
                            ).filter(
                                "contract_signed_pdf_download_link",
                                "not.is",
                                "null",
                            )
                else:
                    or_clauses = []
                    for contract_status_value in contract_status_list:
                        clause = _build_contract_status_clause(contract_status_value)
                        if clause:
                            or_clauses.append(clause)

                    if or_clauses:
                        query = query.or_(",".join(or_clauses))

        else:  # effective_query_type == "or"
            or_clauses = []

            # Both status and contract filters exist here by construction
            if len(status_list) == 1:
                or_clauses.append(f"status.eq.{status_list[0]}")
            else:
                statuses_clause = ",".join(status_list)
                or_clauses.append(f"status.in.({statuses_clause})")

            for contract_status_value in contract_status_list:
                clause = _build_contract_status_clause(contract_status_value)
                if clause:
                    or_clauses.append(clause)

            if or_clauses:
                query = query.or_(",".join(or_clauses))

        query = query.limit(items_per_page).offset((page - 1) * items_per_page)

        try:
            response = query.execute()
        except Exception as e:
            contribution_logger.error(f"Failed to retrieve contributions: {e}")
            raise general_errors.DatabaseError

        sanitized_data = []
        for record in response.data or []:
            record_copy = {
                key: value
                for key, value in record.items()
                if key
                not in {
                    "contract_signed_pdf_download_link",
                    "contract_unsigned_pdf_download_link",
                }
            }
            record_copy["contract_status"] = _determine_contract_status(record)
            sanitized_data.append(record_copy)

        response.data = sanitized_data
        return response

    # For individual contribution access
    try:
        contribution_uid = str(contribution_payload)
    except ValueError:
        contribution_logger.error(
            f"Invalid contribution ID format for payload {contribution_payload}"
        )
        raise InvalidPayloadError

    # First, get the contribution to check ownership
    query = (
        course_contribution_db.select("*")
        .eq("contribution_uid", contribution_uid)
        .limit(1)
    )

    try:
        response = query.execute()
    except Exception as e:
        contribution_logger.error(
            f"Failed to retrieve contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    if not response.data:
        raise general_errors.DataNotFoundError

    contribution_data = response.data[0]
    contribution_data["contract_status"] = _determine_contract_status(
        contribution_data
    )
    course_owner_uid = contribution_data.get("course_owner_uid")

    # Permission control for individual contribution
    is_admin = verify_permission(token_payload.uid, 0, "CONTRIBUTION_MANAGEMENT")

    if course_owner_uid is not None:
        # Contribution is bonded to an account
        if not is_admin and course_owner_uid != token_payload.uid:
            # User is not admin and not the owner
            raise general_errors.PermissionDeniedError
    # If course_owner_uid is None, anyone can access (no additional check needed)

    # JSONB and array fields (`course_tutor` and `use_ai_tool`) are automatically
    # deserialized by the database client.

    # Fetch mailing address if exists
    try:
        mailing_address_response = (
            contribution_mail_address_db.select("*")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )

        if mailing_address_response.data:
            mailing_address_data = mailing_address_response.data[0]
            contribution_data["mailing_address"] = {
                "address": mailing_address_data.get("address"),
                "postcode": mailing_address_data.get("postcode"),
                "recipient_name": mailing_address_data.get("recipient_name"),
                "created_at": mailing_address_data.get("created_at"),
                "send_at": mailing_address_data.get("send_at"),
                "is_mailed": mailing_address_data.get("send_at") is not None,
            }
        else:
            contribution_data["mailing_address"] = None
    except Exception as e:
        contribution_logger.error(
            f"Failed to fetch mailing address for contribution {contribution_uid}: {e}"
        )
        # Don't fail the main request if mailing address fetch fails
        contribution_data["mailing_address"] = None

    return contribution_data


@router.post("/{contribution_uid}/approve", tags=["contribution", "admin"])
def approve_contribution(
    contribution_uid: str,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Approves a pending contribution.

    Functionality:
    - Fetches the contribution data from the database.
    - Verifies that the contribution status is 'pending'.
    - Creates a dedicated, shareable folder in Google Drive for course materials.
    - Copies template files (Sheet and Docs) into the newly created Google Drive folder.
    - Updates the contribution record in the database with the status 'approve', the Google Drive folder link, and folder ID.

    Parameters:
    - contribution_uid: The unique identifier for the contribution to be approved.

    Usage:
    Requires admin privileges (currently commented out).
    Called via `POST /contributions/{contribution_uid}/approve`.

    Returns:
    - A dictionary containing the approval status, a message, and the updated contribution data.

    Error handling:
    - Raises `DatabaseError` for database query or update failures.
    - Raises `DataNotFoundError` if the contribution does not exist.
    - Raises `SubmissionNotPendingError` if the contribution is not in a 'pending' state.
    - Raises `HTTPException` with status 500 if the Google Drive service fails to initialise or if folder/file operations fail.
    """
    if not verify_permission(token_payload.uid, 0, "CONTRIBUTION_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    # 1. Fetch existing contribution data first.
    try:
        contribution_response = (
            course_contribution_db.select("*")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
    except Exception as e:
        contribution_logger.error(
            f"Database error when fetching contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    if not contribution_response.data:
        contribution_logger.error(f"contribution with ID {contribution_uid} not found.")
        raise general_errors.DataNotFoundError

    if contribution_response.data[0]["status"] != "pending":
        contribution_logger.error(
            f"contribution with ID {contribution_uid} is not pending."
        )
        raise general_errors.SubmissionNotPendingError

    contribution_data = contribution_response.data[0]

    course_name = contribution_data.get("course_name", "Untitled Course")

    # 2. Create folder in Google Drive.
    gdrive_service = get_gdrive_service()
    if not gdrive_service:
        contribution_logger.error("Failed to initialise Google Drive service.")
        raise HTTPException(
            status_code=500, detail="Google Drive service could not be initialised."
        )

    folder_name = f"{course_name}"
    folder_info = create_shared_folder(gdrive_service, folder_name)

    if not folder_info or not folder_info.get("link"):
        contribution_logger.error(
            f"Failed to create a shared folder for contribution {contribution_uid}."
        )
        raise HTTPException(
            status_code=500, detail="Failed to create Google Drive folder."
        )

    shareable_link = folder_info["link"]
    gdrive_folder_id = folder_info["id"]

    try:
        # copy GOOGLE_DRIVE_SHEET_ID file to the new folder
        gdrive_service.files().copy(
            fileId=config.GOOGLE_DRIVE_SHEET_ID,
            body={"parents": [gdrive_folder_id], "name": "課程檔案資訊"},
            supportsAllDrives=True,
        ).execute()

        # copy GOOGLE_DRIVE_DOCS_ID file to the new folder
        gdrive_service.files().copy(
            fileId=config.GOOGLE_DRIVE_DOCS_ID,
            body={"parents": [gdrive_folder_id], "name": "需要幫忙嗎？請點我！"},
            supportsAllDrives=True,
        ).execute()
    except HttpError as error:
        contribution_logger.error(
            f"An error occurred while copying template files for contribution {contribution_uid}: {error}"
        )
        # Consider a cleanup action here, like deleting the created folder.
        raise HTTPException(
            status_code=500, detail="Failed to copy template files in Google Drive."
        )

    # 3. Update database record with new status and Google Drive link.
    update_data = {
        "status": "approve",
        "google_drive_link": shareable_link,
        "google_drive_folder_id": gdrive_folder_id,
    }

    try:
        query_response = (
            course_contribution_db.update(update_data)
            .eq("contribution_uid", contribution_uid)
            .execute()
        )

        if not query_response.data:
            # This case might occur if the ID does not exist, but we checked earlier.
            raise general_errors.DataNotFoundError

    except Exception as e:
        contribution_logger.error(
            f"Failed to update contribution {contribution_uid} status to approved: {e}"
        )
        # Potentially implement a rollback for the Google Drive folder creation here.
        raise general_errors.DatabaseError

    # 4. Send email to user
    email_sent = send_submit_approved_email(contribution_uid)
    if not email_sent:
        contribution_logger.error(
            f"Failed to send submit approved email or notification to {contribution_uid}"
        )

    response = {
        "status": "approved",
        "message": "Contribution approved.",
        "data": query_response.data[0],
    }
    return response


@router.post("/{contribution_uid}/reject", tags=["contribution", "admin"])
def reject_contribution(
    contribution_uid: str,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Rejects a pending contribution.

    Functionality:
    - Updates the status of a contribution to 'reject' in the database.

    Parameters:
    - contribution_uid: The unique identifier for the contribution to be rejected.

    Usage:
    Requires admin privileges (currently commented out).
    Called via `POST /contributions/{contribution_uid}/reject`.

    Returns:
    - A dictionary containing a success status, a message, and the updated contribution data.

    Error handling:
    - Raises `DataNotFoundError` if the contribution does not exist.
    - Raises `DatabaseError` if the database update fails.
    """
    if not verify_permission(token_payload.uid, 0, "CONTRIBUTION_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    update_data = {"status": "reject"}
    try:
        query = (
            course_contribution_db.update(update_data)
            .eq("contribution_uid", contribution_uid)
            .execute()
        )
        if not query.data:
            raise general_errors.DataNotFoundError

    except Exception as e:
        contribution_logger.error(
            f"Failed to update contribution {contribution_uid} to rejected: {e}"
        )
        raise general_errors.DatabaseError

    # 5. Send email to user
    email_sent = send_submit_rejected_email(contribution_uid)
    if not email_sent:
        contribution_logger.error(
            f"Failed to send submit rejected email to {contribution_uid}"
        )

    return {
        "status": "success",
        "message": "Contribution rejected.",
        "data": query.data[0],
    }


@router.post("/{contribution_uid}/submit_files/preview", tags=["contribution", "admin"])
def submit_files_preview(
    contribution_uid: str,
    payload: File_Submission_Preview_Data,
    force_update_thumbnail: bool = Query(
        False, description="Force update thumbnails from Google Drive"
    ),
):
    """
    Previews the file submission for a contribution to validate content before processing.

    Functionality:
    - Retrieves file information from the contribution's associated Google Drive folder.
    - Analyzes video files and their metadata (names, sizes, formats).
    - Validates file formats and identifies any invalid video files.
    - Returns comprehensive preview data including video count and file structure.
    - Returns local thumbnail URLs that point to the contribution thumbnail endpoint.

    Parameters:
    - contribution_uid: The unique identifier for the contribution to preview.
    - payload: A `File_Submission_Preview_Data` object containing preview configuration.
    - force_update_thumbnail: If True, forces refresh of thumbnails from Google Drive.

    Usage:
    Used by admins and contributors to check the contents of a submission source before formally submitting.
    Helps validate that all required files are present and in correct formats.
    Called via `POST /contributions/{contribution_uid}/submit_files/preview`.

    Returns:
    - A dictionary containing:
        - total_video_count: Number of video files found
        - invalid_video_count: Number of invalid video files
        - valid_video_list: List of valid video files with metadata and local thumbnail URLs
        - folder_structure: Overview of the Google Drive folder contents

    Error handling:
    - Raises `DataNotFoundError` if the contribution or Google Drive folder does not exist.
    - Raises `HTTPException` with status 500 if Google Drive API access fails.
    - Dependent on the called service (`get_gdrive_submission_preview`) for specific error handling.
    """
    return get_gdrive_submission_preview(contribution_uid, force_update_thumbnail)


@router.post("/{contribution_uid}/submit_files", tags=["contribution", "admin"])
async def submit_files(
    contribution_uid: str,
    payload: File_Submission_Data,
    background_tasks: BackgroundTasks,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Submits course files from a Google Drive folder and creates an associated group.

    Functionality:
    - Verifies that the contribution is approved and the user is the owner.
    - Processes video files from the contribution's Google Drive folder.
    - Validates that the source contains videos.
    - Updates the contribution record with metadata about the videos and sets the status to 'process_pending'.
    - Creates a new group for the course.
    - Links the newly created group to the contribution record.
    - Generates and uploads banners using og_banner.py for both group and course.

    Parameters:
    - contribution_uid: The unique identifier for the contribution.
    - payload: A `File_Submission_Data` object containing the group name and description.
    - background_tasks: Background tasks for non-critical operations.
    - token_payload: The authenticated user's data.

    Usage:
    Requires user authentication. The user must be the owner of the contribution.
    Files are read from the google_drive_folder_id from the contribution record.
    Called via `POST /contributions/{contribution_uid}/submit_files`.

    Returns:
    - A dictionary containing the status, a success message, and data for the created group, the course, and the contribution.

    Error handling:
    - Raises `DatabaseError` for database query or update failures.
    - Raises `DataNotFoundError` if the contribution does not exist.
    - Raises `HTTPException` with status 400 if:
        - The contribution is not in 'approve' status.
        - The user is not the owner of the contribution.
        - The submission source (GDrive) contains no videos.
        - Invalid files are found in the Google Drive folder.
    """

    # Validate contribution and get data
    try:
        contribution_data = (
            course_contribution_db.select("*")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
    except Exception as e:
        contribution_logger.error(
            f"Failed to retrieve contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    if not contribution_data.data:
        contribution_logger.error(
            f"Contribution {contribution_uid} not found for file submission."
        )
        raise general_errors.DataNotFoundError

    contribution_record = contribution_data.data[0]

    # Batch validation checks
    validation_errors = []
    if contribution_record.get("status") != "approve":
        validation_errors.append(
            f"Contribution is not approved. Current status: {contribution_record.get('status')}"
        )

    if contribution_record.get("course_owner_uid") != token_payload.uid:
        validation_errors.append("You are not the owner of this contribution.")

    if contribution_record.get("google_drive_folder_id") is None:
        validation_errors.append("No Google Drive folder ID found.")

    if validation_errors:
        error_message = f"Validation failed for contribution {contribution_uid}: {'; '.join(validation_errors)}"
        contribution_logger.error(error_message)
        raise HTTPException(status_code=400, detail=validation_errors[0])

    # Get Google Drive submission data and validate files
    gdrive_submission_data = get_gdrive_submission_preview(contribution_uid)

    file_validation_errors = []
    if gdrive_submission_data.get("total_video_count") == 0:
        file_validation_errors.append("No files found in the Google Drive folder.")

    if gdrive_submission_data.get("invalid_video_count") > 0:
        file_validation_errors.append("Invalid files found in the Google Drive folder.")

    if file_validation_errors:
        error_message = f"File validation failed for contribution {contribution_uid}: {'; '.join(file_validation_errors)}"
        contribution_logger.error(error_message)
        raise HTTPException(status_code=400, detail=file_validation_errors[0])

    # Clean and serialize data for database storage
    serializable_data = clean_gdrive_data(gdrive_submission_data)

    # Update contribution status and metadata
    try:
        course_contribution_db.update(
            {
                "google_drive_video_metadata": serializable_data,
                "status": "process_pending",
            }
        ).eq("contribution_uid", contribution_uid).execute()
    except Exception as e:
        contribution_logger.error(
            f"Error updating GDrive metadata for contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    # Use default contribution group from config and create course
    group_id = config.DEFAULT_CONTRIBUTION_GROUP_ID
    course_data = await create_course_for_contribution(
        payload, contribution_record, token_payload.uid, group_id
    )

    course_id = course_data["id"]

    # Update contribution with group_id and course_id
    try:
        course_contribution_db.update(
            {
                "group_id": group_id,
                "course_id": course_id,
            }
        ).eq("contribution_uid", contribution_uid).execute()
    except Exception as e:
        contribution_logger.error(
            f"Failed to update contribution with group_id and course_id for contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    # Schedule background tasks for banner generation and file processing
    background_tasks.add_task(
        process_banners_and_uploads,
        contribution_uid,
        group_id,
        course_id,
        token_payload.uid,
        serializable_data,
    )

    # Schedule email notification
    background_tasks.add_task(send_file_submitted_email, contribution_uid)
    background_tasks.add_task(send_approve_notification_email, contribution_uid)

    response = {
        "status": "success",
        "message": f"Course created successfully in group {group_id}. Banner generation and file processing will continue in the background.",
        "group_id": group_id,
        "course_data": course_data,
        "video_metadata": serializable_data,
        "contribution_data": contribution_record,
    }
    return response


# @router.post("/{contribution_uid}/disable_google_drive_folder_edit_permission_test", tags=["contribution", "admin"])
# def disable_google_drive_folder_edit_permission_test(
#     contribution_uid: str,
# ):
#     disable_google_drive_folder_edit_permission(contribution_uid)
#     return {"status": "success", "message": "Google Drive folder edit permission disabled successfully."}


@router.post("/{contribution_uid}/bond", tags=["contribution", "admin"])
def bond_account_to_contribution_uid(
    contribution_uid: str,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Bonds the authenticated user's account to a contribution as its owner.

    Functionality:
    - Associates the user's UID (`course_owner_uid`) with a specific contribution record.
    - Checks if the contribution is already bonded to an account.

    Parameters:
    - contribution_uid: The unique identifier for the contribution.
    - token_payload: The authenticated user's data, obtained from the token.

    Usage:
    Requires user authentication. A user calls this to claim ownership of a contribution they made.
    Called via `POST /contributions/{contribution_uid}/bond`.

    Returns:
    - A dictionary with a success status and message.

    Error handling:
    - Raises `DatabaseError` if database operations fail.
    - Raises `DataNotFoundError` if the contribution does not exist.
    - Raises `HTTPException` with status 400 if the contribution is already bonded to an account.
    """
    try:
        contribution_data = (
            course_contribution_db.select("*")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
    except Exception as e:
        contribution_logger.error(
            f"Failed to retrieve contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    if not contribution_data.data:
        raise general_errors.DataNotFoundError

    # if contribution_data.data[0].get("status") != "pending":
    #     raise HTTPException(status_code=400, detail="Contribution is not pending.")

    if contribution_data.data[0].get("course_owner_uid") is not None:
        error_message = f"Contribution {contribution_uid} is already bonded to account {contribution_data.data[0].get('course_owner_uid')}."
        contribution_logger.error(error_message)
        raise HTTPException(
            status_code=400, detail="This contribution is already bonded to an account."
        )

    try:
        course_contribution_db.update(
            {
                "course_owner_uid": token_payload.uid,
            }
        ).eq("contribution_uid", contribution_uid).execute()
    except Exception as e:
        contribution_logger.error(
            f"Failed to bond account to contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    return {
        "status": "success",
        "message": "Account bonded to contribution successfully.",
    }


@router.get("/{contribution_uid}/bond", tags=["contribution", "admin"])
def getbond_account_to_contribution_uid(
    contribution_uid: str,
):
    """
    Retrieves the account information for the user bonded to a contribution.

    Functionality:
    - Fetches the `course_owner_uid` from a contribution record.

    Parameters:
    - contribution_uid: The unique identifier for the contribution.

    Usage:
    Does not require authentication. Used to check which user account is the owner of a contribution.
    Called via `GET /contributions/{contribution_uid}/bond`.

    Returns:
    - A dictionary containing the `uid` of the bonded user. Returns `uid: None` if no account is bonded.

    Error handling:
    - Raises `DatabaseError` if the database query fails.
    - Raises `DataNotFoundError` if the contribution does not exist.
    """
    try:
        contribution_data = (
            course_contribution_db.select("course_owner_uid")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
    except Exception as e:
        contribution_logger.error(
            f"Failed to retrieve contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    if not contribution_data.data:
        raise general_errors.DataNotFoundError

    response = {
        "uid": contribution_data.data[0].get("course_owner_uid"),
    }

    return response


@router.post("/{contribution_uid}/upload_file", tags=["contribution", "admin"])
async def upload_file(
    contribution_uid: str,
    payload: File_Upload_Data,
):
    """
    Downloads video files from Google Drive and uploads them to Cloudflare Stream for processing.

    Functionality:
    - Validates the provided passcode and Google Drive file ID.
    - Retrieves contribution data and verifies status and permissions.
    - Downloads video files from Google Drive to temporary storage.
    - Extracts metadata including title, description, thumbnail, and duration.
    - Creates content records in the database with proper ordering.
    - Uploads video files to Cloudflare Stream using TUS protocol.
    - Updates content and contribution status throughout the process.
    - Handles custom thumbnails and Google Drive auto-generated thumbnails.

    Parameters:
    - contribution_uid: The unique identifier for the contribution.
    - payload: File upload data containing:
        - google_drive_file_id: ID of the Google Drive file to process
        - file_name: Optional custom name for the file
        - code: Authentication passcode for the operation

    Usage:
    Used internally by the system to process video files from approved contributions.
    Typically called automatically when processing submission files from Google Drive.
    Called via `POST /contributions/{contribution_uid}/upload_file`.

    Returns:
    - A dictionary containing:
        - status: Success/failure status
        - message: Descriptive message about the operation
        - data: Detailed information about the created content including:
            - content_id: Database ID of the created content
            - course_id: Associated course ID
            - video_id: Cloudflare Stream video ID
            - title: Final video title
            - description: Video description
            - order: Content order in the course
            - upload_status: Current processing status
            - file_size: Size of the uploaded file
            - source_type: Always "google_drive"
            - source_id: Google Drive file ID
            - thumbnail_uri: URI of the video thumbnail

    Error handling:
    - Raises `HTTPException` with status 400 for invalid passcode or missing Google Drive file ID.
    - Raises `DatabaseError` for database query or update failures.
    - Raises `DataNotFoundError` if the contribution does not exist.
    - Raises `HTTPException` with status 400 if contribution status is not 'approve' or 'process_pending'.
    - Raises `HTTPException` with status 400 if contribution is not associated with a group or course.
    - Raises `HTTPException` with status 500 for Google Drive download failures or Cloudflare Stream upload failures.
    - Updates content status to "error" if any step fails during processing.
    - Automatically cleans up temporary files regardless of success or failure.
    """

    if payload.code != config.PASSCODE:
        raise HTTPException(status_code=400, detail="Invalid passcode")

    # 1. Validate input parameters
    if not payload.google_drive_file_id:
        raise HTTPException(
            status_code=400,
            detail="Must provide google_drive_file_id",
        )

    # 2. Get contribution data
    try:
        contribution_response = (
            course_contribution_db.select("*")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
    except Exception as e:
        contribution_logger.error(
            f"Failed to retrieve contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    if not contribution_response.data:
        contribution_logger.error(
            f"Contribution {contribution_uid} not found for file upload."
        )
        raise general_errors.DataNotFoundError

    contribution_data = contribution_response.data[0]

    # 3. Validate contribution status and permissions
    if contribution_data.get("status") not in [
        "approve",
        "process_pending",
        "processing",
    ]:
        raise HTTPException(
            status_code=400,
            detail=f"Contribution status must be 'approve' or 'process_pending', current status: {contribution_data.get('status')}",
        )

    # 4. Get group and course information
    group_id = contribution_data.get("group_id")
    if not group_id:
        raise HTTPException(
            status_code=400, detail="Contribution is not associated with any group"
        )

    course_id = contribution_data.get("course_id")
    if not course_id:
        raise HTTPException(
            status_code=400, detail="Contribution is not associated with any course"
        )

    # 5. Verify user permissions

    # 6. Prepare content data and retrieve metadata from Google Drive
    file_metadata = {}  # Initialize for scope
    thumbnail_uri = None
    video_duration_seconds = 0

    # Handle Google Drive file - use submission preview to get metadata
    try:
        file_metadata = get_gdrive_file_metadata_from_submission(
            contribution_uid, payload.google_drive_file_id
        )

        final_title = file_metadata.get(
            "title",
            payload.file_name or f"Drive File {payload.google_drive_file_id}",
        )
        final_description = file_metadata.get("description", "")

        # Enhanced thumbnail handling logic
        thumbnail_uri = None

        # First, try to get custom thumbnail from submission metadata
        submission_thumbnail = file_metadata.get("thumbnail")
        if submission_thumbnail:
            # Check if this is a custom thumbnail (from _find_thumbnail_file)
            # We can identify this by checking if it was generated by our custom logic
            try:
                # Get Google Drive folder files to check for custom thumbnail
                gdrive_service = get_gdrive_service()
                google_drive_folder_id = contribution_data.get("google_drive_folder_id")

                if gdrive_service and google_drive_folder_id:
                    # Get file name from Google Drive API
                    file_info = (
                        gdrive_service.files()
                        .get(
                            fileId=payload.google_drive_file_id,
                            fields="name",
                            supportsAllDrives=True,
                        )
                        .execute()
                    )
                    video_filename = file_info.get("name", "")

                    # Get all files in the folder
                    drive_files_list = (
                        gdrive_service.files()
                        .list(
                            q=f"'{google_drive_folder_id}' in parents and trashed = false",
                            fields="files(id, name, mimeType)",
                            supportsAllDrives=True,
                            includeItemsFromAllDrives=True,
                        )
                        .execute()
                        .get("files", [])
                    )

                    # Look for custom thumbnail file
                    from app.endpoints.contribution.services import _find_thumbnail_file

                    custom_thumbnail_id = _find_thumbnail_file(
                        video_filename, drive_files_list
                    )

                    if custom_thumbnail_id:
                        # Use custom thumbnail with enhanced size
                        from app.endpoints.contribution.services import (
                            _get_public_thumbnail_url,
                        )

                        thumbnail_uri = _get_public_thumbnail_url(custom_thumbnail_id)
                        contribution_logger.info(
                            f"Using custom thumbnail for file: {video_filename}"
                        )
                    else:
                        # No custom thumbnail found, try Google Drive auto-generated thumbnail
                        try:
                            thumbnail_uri = _get_public_thumbnail_url(
                                payload.google_drive_file_id
                            )
                            contribution_logger.info(
                                f"Using Google Drive auto-generated thumbnail for file: {video_filename}"
                            )
                        except Exception as thumb_error:
                            contribution_logger.warning(
                                f"Google Drive thumbnail failed: {thumb_error}"
                            )
                            thumbnail_uri = None
                else:
                    # Fallback to submission metadata thumbnail if Google Drive service fails
                    thumbnail_uri = submission_thumbnail

            except Exception as e:
                contribution_logger.warning(
                    f"Error in enhanced thumbnail processing: {e}"
                )
                # Fallback to Google Drive auto-generated thumbnail
                try:
                    from app.endpoints.contribution.services import (
                        _get_public_thumbnail_url,
                    )

                    thumbnail_uri = _get_public_thumbnail_url(
                        payload.google_drive_file_id
                    )
                    contribution_logger.info(f"Using fallback Google Drive thumbnail")
                except Exception as thumb_error:
                    contribution_logger.warning(
                        f"Fallback Google Drive thumbnail failed: {thumb_error}"
                    )
                    thumbnail_uri = None
        else:
            # No thumbnail in submission metadata, try Google Drive auto-generated thumbnail
            try:
                from app.endpoints.contribution.services import (
                    _get_public_thumbnail_url,
                )

                thumbnail_uri = _get_public_thumbnail_url(payload.google_drive_file_id)
                contribution_logger.info(
                    f"Using Google Drive auto-generated thumbnail (no submission thumbnail)"
                )
            except Exception as thumb_error:
                contribution_logger.warning(
                    f"Google Drive thumbnail failed: {thumb_error}"
                )
                thumbnail_uri = None

        contribution_logger.info(
            f"Retrieved Google Drive metadata from submission: {final_title}, thumbnail: {thumbnail_uri}"
        )

    except Exception as e:
        contribution_logger.error(
            f"Error fetching Google Drive metadata from submission: {e}"
        )
        final_title = payload.file_name or f"Drive File {payload.google_drive_file_id}"
        final_description = ""
        file_metadata = {}  # Reset on error

        # Try to get Google Drive auto-generated thumbnail as fallback
        try:
            from app.endpoints.contribution.services import _get_public_thumbnail_url

            thumbnail_uri = _get_public_thumbnail_url(payload.google_drive_file_id)
            contribution_logger.info(
                f"Using fallback Google Drive thumbnail after metadata error"
            )
        except Exception as thumb_error:
            contribution_logger.warning(
                f"Fallback Google Drive thumbnail failed: {thumb_error}"
            )
            thumbnail_uri = None

    # 8. Update status to "processing"
    try:
        contents_db.update({"status": "processing"}).eq("id", content_id).execute()
    except Exception as e:
        contribution_logger.error(f"Error updating content status: {e}")

    temp_file_path = None

    try:
        # Use mkstemp to immediately close the file descriptor, allowing external tools to overwrite the path safely
        _fd, temp_file_path = tempfile.mkstemp(suffix=".mp4")
        os.close(_fd)

        contribution_logger.info(
            f"Downloading Google Drive file: {payload.google_drive_file_id}"
        )
        success = await download_google_drive_file(
            payload.google_drive_file_id, temp_file_path
        )
        if not success:
            raise Exception("Google Drive file download failed")
    except Exception as e:
        contribution_logger.error(f"Error downloading Google Drive file: {e}")
        raise HTTPException(status_code=500, detail=f"File download failed: {str(e)}")

    # 7. Create content record
    try:

        # Get content order - prefer metadata order if available
        if payload.google_drive_file_id and file_metadata.get("order") is not None:
            order = file_metadata.get("order")
            contribution_logger.info(f"Using order from submission metadata: {order}")
        else:
            try:
                order = get_contents_count_by_course_id(course_id) + 1
            except:
                order = 1

        content_data = {
            "course_id": course_id,
            "title": final_title,
            "type": "video",
            "order": order,
            "status": "upload_pending",
            "description": final_description,
            "thumbnail_uri": thumbnail_uri,
        }

        contents_response = contents_db.insert(content_data).execute()

        if not contents_response.data:
            raise Exception("Failed to create content record")

        content_id = contents_response.data[0]["id"]

    except Exception as e:
        contribution_logger.error(f"Error creating content record: {e}")
        raise general_errors.DatabaseError

    try:

        # 9. Extract video duration from metadata
        video_duration_seconds = file_metadata.get("duration_second", 0)
        contribution_logger.info(
            f"Video duration from Google Drive metadata: {video_duration_seconds} seconds"
        )

        # 10. Get file size
        file_size = os.path.getsize(temp_file_path)
        contribution_logger.info(f"Downloaded file size: {file_size} bytes")

        # 11. Create Cloudflare Stream upload
        from app.utils.cloudflare import stream

        # Use actual video duration if available, otherwise fall back to config default
        max_duration_for_upload = (
            video_duration_seconds
            if video_duration_seconds > 0
            else config.CLOUDFLARE_MAX_DURATION_SECONDS
        )

        upload_link_data = stream.get_direct_upload_link_tus(
            group_id=group_id,
            course_id=course_id,
            content_id=content_id,
            upload_length=file_size,
            max_duration_seconds=max_duration_for_upload,
        )

        video_id = upload_link_data["uid"]
        upload_url = upload_link_data["upload_link"]

        # 12. Update content record with video_id
        try:
            update_payload = {"data": video_id}
            if video_duration_seconds > 0:
                update_payload["max_duration_seconds"] = video_duration_seconds
            contents_db.update(update_payload).eq("id", content_id).execute()
        except Exception as e:
            contribution_logger.error(f"Error updating content with video_id: {e}")

        # 13. Upload file to Cloudflare Stream
        contribution_logger.info(f"Uploading to Cloudflare Stream: {upload_url}")
        success = await upload_to_cloudflare_stream(
            temp_file_path, upload_url, file_size
        )

        if not success:
            raise Exception("Upload to Cloudflare Stream failed")

        # 14. Update status to "processing" (waiting for Cloudflare processing)
        try:
            contents_db.update({"status": "processing"}).eq("id", content_id).execute()
        except Exception as e:
            contribution_logger.error(
                f"Error updating content status to processing: {e}"
            )

        # 15. Update contribution status
        try:
            course_contribution_db.update({"status": "processing"}).eq(
                "contribution_uid", contribution_uid
            ).execute()
        except Exception as e:
            contribution_logger.error(f"Error updating contribution status: {e}")

        # 16. Return success response
        response = {
            "status": "success",
            "message": "File successfully downloaded and uploaded to Cloudflare Stream",
            "data": {
                "content_id": content_id,
                "course_id": course_id,
                "video_id": video_id,
                "title": final_title,
                "description": final_description,
                "order": order,
                "upload_status": "processing",
                "file_size": file_size,
                "source_type": "google_drive",
                "source_id": payload.google_drive_file_id,
                "thumbnail_uri": thumbnail_uri,
            },
        }

        contribution_logger.info(
            f"Successfully uploaded content {content_id} for contribution {contribution_uid}"
        )

        return response

    except Exception as e:
        contribution_logger.error(f"Error during upload process: {e}")

        # Update content status to error
        try:
            contents_db.update({"status": "error", "err_code": str(e)}).eq(
                "id", content_id
            ).execute()
        except:
            pass

        raise HTTPException(status_code=500, detail=f"File upload failed: {str(e)}")

    finally:
        # Clean up temporary files
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
                contribution_logger.info(f"Cleaned up temporary file: {temp_file_path}")
            except Exception as e:
                contribution_logger.error(f"Error cleaning up temp file: {e}")


@router.post("/{contribution_uid}/release", tags=["contribution", "admin"])
def release_contribution(
    contribution_uid: str,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Releases a processed contribution to the public by enabling the course and generating rewards.

    Functionality:
    - Verifies admin permissions for contribution management.
    - Retrieves contribution data and validates existence.
    - Enables the associated course making it publicly accessible.
    - Creates 5 promotional coupon codes for the contributor.
    - Updates the contribution record with generated coupon codes.
    - Sends a release notification email to the contributor.

    Parameters:
    - contribution_uid: The unique identifier for the contribution to be released.
    - token_payload: Authenticated user data obtained from JWT token verification.

    Usage:
    Requires admin privileges with CONTRIBUTION_MANAGEMENT permission.
    Used as the final step in the contribution process to make courses live.
    Called via `POST /contributions/{contribution_uid}/release`.

    Returns:
    - A dictionary containing:
        - status: Success status ("success")
        - message: Confirmation message with course name
        - coupons: List of 5 generated coupon codes for the contributor

    Error handling:
    - Raises `PermissionDeniedError` if user lacks CONTRIBUTION_MANAGEMENT permission.
    - Raises `SubmissionNotFoundError` if the contribution does not exist.
    - Raises `DatabaseError` for database query or update failures.
    - Raises `CouponCreateError` if coupon generation fails.
    - Logs email sending failures but does not interrupt the process.
    """
    # 1. verify permission
    if not verify_permission(token_payload.uid, 0, "CONTRIBUTION_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    # 2. get contribution data
    try:
        contribution_data = (
            course_contribution_db.select("course_id, course_name, status")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        ).data

    except Exception as e:
        logger.error(f"Failed to get contribution data: {e}")
        raise general_errors.DatabaseError
    
    if not contribution_data:
        raise general_errors.SubmissionNotFoundError
    if status := contribution_data[0].get("status") not in ["processing", "release_pending"]:
        raise general_errors.InvalidSubmissionStatusError

    contribution = contribution_data[0]
    course_id = contribution["course_id"]
    course_name = contribution["course_name"]


    # 3. enable course
    try:
        courses_db.update({"enable": True}).eq("id", course_id).execute()
    except Exception as e:
        logger.error(f"Failed to enable course: {e}")
        raise general_errors.DatabaseError

    # 4. create 5 coupons
    coupons = []
    try:
        for _ in range(5):
            coupon_code = f"CC{str(shortuuid.uuid())[:3].upper()}"
            coupon_data = {
                "coupon_code": coupon_code,
                "name": f"發布課程「{course_name}」專屬優惠券",
                "description": f"此優惠券提供給課程「{course_name}」的投稿者。",
                "coupon_type": CouponType.full_order.value,
                "max_usage": 1,
                "per_user_limit": 1,
                "valid_from": datetime.now(timezone.utc).isoformat(),
                "valid_until": (
                    datetime.now(timezone.utc) + timedelta(days=365)
                ).isoformat(),
                "created_by": token_payload.uid,
                "is_active": True,
            }
            created_coupon = coupon_db.insert(coupon_data).execute().data
            coupons.append(created_coupon[0]["coupon_code"])

    except Exception as e:
        logger.error(f"Failed to create coupons: {e}")
        raise general_errors.CouponCreateError

    # 5. update contribution with coupons
    try:
        (
            course_contribution_db.update({"coupons": coupons, "status": "released"})
            .eq("contribution_uid", contribution_uid)
            .execute()
        )
    except Exception as e:
        logger.error(f"Failed to update contribution with coupons: {e}")
        raise general_errors.DatabaseError

    # 6. send release email
    send_released_email(contribution_uid)

    return {
        "status": "success",
        "message": f"Course '{course_name}' has been released.",
        "coupons": coupons,
    }


# @router.get("/{contribution_uid}/banner", tags=["contribution"])
# def get_contribution_banner(contribution_uid: str):
#     """
#     Returns a banner image for the contribution.
#     """
#     try:
#         image_stream = get_banner(contribution_uid, "channel")
#         return StreamingResponse(image_stream, media_type="image/png")
#     except general_errors.DataNotFoundError:
#         raise HTTPException(status_code=404, detail="Contribution not found.")


@router.post("/{contribution_uid}/contract/upload", tags=["contribution", "admin"])
def contract_upload(
    contribution_uid: str,
    file: UploadFile,
    type: Literal["unsigned", "signed"] = Query(
        ..., description="Contract type: unsigned or signed"
    ),
    token_payload: User_Data = Depends(verify_token),
):
    """
    Uploads a contract document to Google Drive and cloud storage for a contribution.

    Functionality:
    - Validates that the uploaded file is a PDF document.
    - Verifies file size constraints (maximum 10MB implied by commented code).
    - Retrieves the Google Drive folder associated with the contribution.
    - Uploads the contract file to the contribution's Google Drive folder with appropriate naming.
    - Updates the contribution record with the appropriate contract link based on type.
    - Stores the contract in cloud storage for backup and access.

    Parameters:
    - contribution_uid: The unique identifier for the contribution.
    - file: The uploaded contract file (must be PDF format).
    - type: Contract type - "unsigned" or "signed".
    - token_payload: Authenticated user data obtained from JWT token verification.

    Usage:
    Used by admins to upload contract documents.
    Requires admin privileges with CONTRIBUTION_MANAGEMENT permission.
    Called via `POST /contributions/{contribution_uid}/contract/upload?type=unsigned` or `?type=signed`.

    Returns:
    - A dictionary containing:
        - Upload status and metadata from Google Drive
        - File information including view link and file ID
        - Storage location details

    Error handling:
    - Raises `PermissionDeniedError` if user lacks CONTRIBUTION_MANAGEMENT permission.
    - Raises `HTTPException` with status 400 if file type is not PDF.
    - Raises `HTTPException` with status 400 if file size exceeds limits (when size validation is enabled).
    - Raises `DatabaseError` if updating the contribution record fails.
    - Raises `DataNotFoundError` if the contribution or Google Drive folder does not exist.
    - Logs errors for failed contribution updates but continues with file upload.

    Note:
    File size validation is currently commented out but should be enabled for production use.
    """
    # 1. verify admin permission
    if not verify_permission(token_payload.uid, 0, "CONTRIBUTION_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    # 2. verify file type only allow pdf
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="File type must be pdf")

    # 3. verify file size only allow 10MB
    # if file.size > 10 * 1024 * 1024:
    #     raise HTTPException(status_code=400, detail="File size must be less than 10MB")

    # 4. upload file to google drive and R2
    gdrive_folder_id = get_gdrive_folder_id(contribution_uid)

    # Set filename and database field based on type
    if type == "unsigned":
        file_name = "契約書及領據_未簽署版本"
        db_field = "contract_unsigned_pdf_download_link"
    else:  # signed
        file_name = "契約書及領據_已簽署版本"
        db_field = "contract_signed_pdf_download_link"

    file_data = upload_file_to_gdrive(file, gdrive_folder_id, file_name)

    # 5. update the appropriate contract link in the contribution
    try:
        course_contribution_db.update({db_field: file_data.get("view_link")}).eq(
            "contribution_uid", contribution_uid
        ).execute()
    except Exception as e:
        contribution_logger.error(f"Failed to update contribution with {db_field}: {e}")
        raise general_errors.DatabaseError

    return {
        "status": "success",
        "message": f"Contract ({type}) uploaded successfully",
        "type": type,
        "data": file_data,
    }


@router.post("/{contribution_uid}/price", tags=["contribution", "admin"])
def update_contribution_price(
    contribution_uid: str,
    price: float = Body(..., description="New price for the contribution"),
    token_payload: User_Data = Depends(verify_token),
):
    """
    Updates the price for a contribution.

    Functionality:
    - Updates the price field in the course_contribution table.
    - Validates that the price is a positive number.
    - Requires admin privileges for contribution management.

    Parameters:
    - contribution_uid: The unique identifier for the contribution.
    - price: The new price value (must be positive).
    - token_payload: Authenticated user data obtained from JWT token verification.

    Usage:
    Used by admins to set or update the price for a contribution.
    Requires admin privileges with CONTRIBUTION_MANAGEMENT permission.
    Called via `POST /contributions/{contribution_uid}/price` with price in request body.

    Returns:
    - A dictionary containing:
        - status: Success status
        - message: Confirmation message
        - data: Updated contribution information including the new price

    Error handling:
    - Raises `PermissionDeniedError` if user lacks CONTRIBUTION_MANAGEMENT permission.
    - Raises `HTTPException` with status 400 if price is not positive.
    - Raises `DataNotFoundError` if the contribution does not exist.
    - Raises `DatabaseError` if updating the contribution record fails.
    """
    # 1. verify admin permission
    if not verify_permission(token_payload.uid, 0, "CONTRIBUTION_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    # 2. validate price is positive
    if price <= 0:
        raise HTTPException(status_code=400, detail="Price must be a positive number")

    # 3. update the price in the contribution
    try:
        updated_contribution = (
            course_contribution_db.update({"price": price})
            .eq("contribution_uid", contribution_uid)
            .execute()
        )

        if not updated_contribution.data:
            raise general_errors.DataNotFoundError

        updated_data = updated_contribution.data[0]

    except Exception as e:
        contribution_logger.error(
            f"Failed to update price for contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    return {
        "status": "success",
        "message": f"Price updated successfully to {price}",
        "data": {
            "contribution_uid": contribution_uid,
            "price": updated_data.get("price"),
            "updated_at": updated_data.get("updated_at"),
        },
    }


@router.post("/{contribution_uid}/course_info", tags=["contribution"])
def course_info_update(
    contribution_uid: str,
    payload: Gdrive_sheet_Data_List,
    # token_payload: User_Data = Depends(verify_token),
):
    """
    Updates course information in the associated Google Sheets document for a contribution.

    Functionality:
    - Accepts structured course data from the payload.
    - Updates the Google Sheets document linked to the contribution's Google Drive folder.
    - Synchronizes course metadata including titles, descriptions, and other course details.
    - Retrieves and returns updated submission preview data after the update.
    - Maintains data consistency between the contribution system and Google Sheets.

    Parameters:
    - contribution_uid: The unique identifier for the contribution whose course info is being updated.
    - payload: A `Gdrive_sheet_Data_List` object containing the course information data to update.

    Usage:
    Used by contributors and admins to update course metadata stored in Google Sheets.
    Allows real-time editing of course information that's synchronized with the submission system.
    Called via `POST /contributions/{contribution_uid}/course_info`.

    Returns:
    - Updated submission preview data containing:
        - Refreshed course information from Google Sheets
        - Video metadata and file structure
        - Synchronized course details and descriptions

    Error handling:
    - Raises `DataNotFoundError` if the contribution or associated Google Sheets document does not exist.
    - Raises `HTTPException` with status 500 if Google Sheets API access fails.
    - Raises `DatabaseError` if data synchronization fails.
    - Dependent on `update_google_sheet_data` and `get_gdrive_submission_preview` services for specific error handling.

    Note:
    Token authentication is currently commented out but should be enabled for production use.
    """
    update_google_sheet_data(contribution_uid, payload)

    response_data = get_gdrive_submission_preview(contribution_uid)

    return response_data


@router.post("/{contribution_uid}/content/thumbnail", tags=["contribution"])
def content_thumbnail_update(
    contribution_uid: str,
    content_name: str,
    file: UploadFile,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Uploads a custom thumbnail image for a specific content item in a contribution.

    Functionality:
    - Verifies that the user is the owner of the contribution.
    - Validates that the uploaded file is an image in supported formats.
    - Enforces file size limits (maximum 10MB).
    - Generates a thumbnail filename based on the video filename (without extension) + "_thumbnail.webp".
    - Uploads the thumbnail to the contribution's Google Drive folder.
    - Associates the thumbnail with the specified content for later use.

    Parameters:
    - contribution_uid: The unique identifier for the contribution.
    - content_name: The name of the content item for which the thumbnail is being uploaded.
    - file: The uploaded thumbnail image file.
    - token_payload: Authenticated user data obtained from JWT token verification.

    Usage:
    Used by content creators to upload custom thumbnails for their video content.
    Improves content presentation and allows for better branding of individual videos.
    Called via `POST /contributions/{contribution_uid}/content/thumbnail`.

    Returns:
    - A dictionary containing:
        - status: Success status
        - message: Confirmation message with content name
        - data: Upload details including:
            - content_name: Name of the content item
            - gdrive_file_id: Google Drive file ID of the uploaded thumbnail
            - gdrive_view_link: Direct view link to the thumbnail in Google Drive
            - filename: Generated thumbnail filename (e.g., "test1_thumbnail.webp")
            - file_size: Size of the uploaded file in bytes

    Error handling:
    - Raises `HTTPException` with status 400 if user is not the contribution owner.
    - Raises `HTTPException` with status 400 if file type is not an image.
    - Raises `HTTPException` with status 400 if file size exceeds 10MB limit.
    - Raises `HTTPException` with status 500 if Google Drive upload fails.
    - Raises `DataNotFoundError` if the contribution does not exist.
    """
    # 1. verify contribution owner
    check_contribution_owner(contribution_uid, token_payload.uid, "approve")

    # 2. verify file type only allow image
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File type must be an image")

    # 3. verify file size (10MB max)
    max_file_size = 10 * 1024 * 1024  # 10MB in bytes
    file.file.seek(0, 2)  # Move to end of file
    file_size = file.file.tell()
    file.file.seek(0)  # Reset to beginning

    if file_size > max_file_size:
        raise HTTPException(status_code=400, detail="File size must be less than 10MB")

    # 4. Extract filename without extension from video_filename
    # For example: "test1.mp4" -> "test1"
    import os
    filename_without_ext = os.path.splitext(content_name)[0]

    # 5. upload file to google drive with standardized thumbnail naming
    gdrive_folder_id = get_gdrive_folder_id(contribution_uid)

    # Create thumbnail filename: {content_name_without_ext}_thumbnail.webp
    thumbnail_filename = f"{filename_without_ext}_thumbnail.webp"

    # Upload to Google Drive
    gdrive_result = upload_file_to_gdrive(file, gdrive_folder_id, thumbnail_filename)

    if not gdrive_result:
        raise HTTPException(
            status_code=500, detail="Failed to upload file to Google Drive"
        )

    # Invalidate the cache for this specific content thumbnail
    try:
        invalidate_thumbnail_cache(contribution_uid, content_name)
        contribution_logger.info(
            f"Cache invalidated for thumbnail: {contribution_uid}/{content_name}"
        )
    except Exception as e:
        contribution_logger.warning(
            f"Failed to invalidate thumbnail cache for {contribution_uid}/{content_name}: {e}"
        )

    return {
        "status": "success",
        "message": f"Content thumbnail for '{content_name}' uploaded successfully",
        "data": {
            "content_name": content_name,
            "gdrive_file_id": gdrive_result.get("id"),
            "gdrive_view_link": gdrive_result.get("view_link"),
            "filename": thumbnail_filename,
            "file_size": file_size,
        },
    }


@router.post("/{contribution_uid}/course/banner", tags=["contribution"])
def course_banner_update(
    contribution_uid: str,
    file: UploadFile,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Uploads a custom banner image for the course associated with a contribution.

    Functionality:
    - Verifies that the user is the owner of the contribution.
    - Validates that the uploaded file is an image in supported formats (JPEG, PNG, GIF, WebP, BMP, TIFF, SVG).
    - Enforces file size limits (maximum 10MB).
    - Determines the appropriate file extension based on content type.
    - Uploads the banner to the contribution's Google Drive folder with a standardized filename.
    - Provides access to the course banner for use in course presentation.

    Parameters:
    - contribution_uid: The unique identifier for the contribution whose course banner is being updated.
    - file: The uploaded banner image file.
    - token_payload: Authenticated user data obtained from JWT token verification.

    Usage:
    Used by course creators to upload custom banner images for their courses.
    Enhances course presentation and branding on the platform.
    Called via `POST /contributions/{contribution_uid}/course/banner`.

    Returns:
    - A dictionary containing:
        - status: Success status
        - message: Confirmation message
        - data: Upload details including:
            - gdrive_file_id: Google Drive file ID of the uploaded banner
            - gdrive_view_link: Direct view link to the banner in Google Drive
            - filename: Generated banner filename ("course_banner" + extension)
            - file_size: Size of the uploaded file in bytes

    Error handling:
    - Raises `HTTPException` with status 400 if user is not the contribution owner.
    - Raises `HTTPException` with status 400 if file type is not an image.
    - Raises `HTTPException` with status 400 if file size exceeds 10MB limit.
    - Raises `HTTPException` with status 500 if Google Drive upload fails.
    - Raises `DataNotFoundError` if the contribution does not exist.
    """
    # 1. verify contribution owner
    check_contribution_owner(contribution_uid, token_payload.uid, "approve")

    # 2. verify file type only allow image
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File type must be an image")

    # 3. verify file size (10MB max)
    max_file_size = 10 * 1024 * 1024  # 10MB in bytes
    file.file.seek(0, 2)  # Move to end of file
    file_size = file.file.tell()
    file.file.seek(0)  # Reset to beginning

    if file_size > max_file_size:
        raise HTTPException(status_code=400, detail="File size must be less than 10MB")

    # Get file extension from content type
    content_type_to_ext = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/gif": ".gif",
        "image/webp": ".webp",
        "image/bmp": ".bmp",
        "image/tiff": ".tiff",
        "image/svg+xml": ".svg",
    }

    file_ext = content_type_to_ext.get(
        file.content_type, ".jpg"
    )  # Default to .jpg if unknown

    # 4. upload file to google drive with content_name_banner
    gdrive_folder_id = get_gdrive_folder_id(contribution_uid)

    # Create course_banner filename based on content name with proper extension
    course_banner_filename = f"course_banner"

    # Upload to Google Drive
    gdrive_result = upload_file_to_gdrive(
        file, gdrive_folder_id, course_banner_filename
    )

    if not gdrive_result:
        raise HTTPException(
            status_code=500, detail="Failed to upload file to Google Drive"
        )

    return {
        "status": "success",
        "message": f"Course banner uploaded successfully",
        "data": {
            "gdrive_file_id": gdrive_result.get("id"),
            "gdrive_view_link": gdrive_result.get("view_link"),
            # "r2_uri": r2_uri,
            "filename": course_banner_filename,
            "file_size": file_size,
        },
    }


# @router.post("/{contribution_uid}/channel/banner", tags=["contribution"])
# def group_banner_update(
#     contribution_uid: str,
#     file: UploadFile,
#     token_payload: User_Data = Depends(verify_token),
# ):
#     """
#     Uploads a custom banner image for the channel (group) associated with a contribution.

#     Functionality:
#     - Verifies that the user is the owner of the contribution.
#     - Validates that the uploaded file is an image in supported formats (JPEG, PNG, GIF, WebP, BMP, TIFF, SVG).
#     - Enforces file size limits (maximum 10MB).
#     - Determines the appropriate file extension based on content type.
#     - Uploads the banner to the contribution's Google Drive folder with a standardized filename.
#     - Provides branding for the channel/group that hosts the course content.

#     Parameters:
#     - contribution_uid: The unique identifier for the contribution whose channel banner is being updated.
#     - file: The uploaded banner image file.
#     - token_payload: Authenticated user data obtained from JWT token verification.

#     Usage:
#     Used by content creators to upload custom banner images for their channels/groups.
#     Enhances channel branding and visual identity on the platform.
#     Called via `POST /contributions/{contribution_uid}/channel/banner`.

#     Returns:
#     - A dictionary containing:
#         - status: Success status
#         - message: Confirmation message
#         - data: Upload details including:
#             - gdrive_file_id: Google Drive file ID of the uploaded banner
#             - gdrive_view_link: Direct view link to the banner in Google Drive
#             - filename: Generated banner filename ("channel_banner" + extension)
#             - file_size: Size of the uploaded file in bytes

#     Error handling:
#     - Raises `HTTPException` with status 400 if user is not the contribution owner.
#     - Raises `HTTPException` with status 400 if file type is not an image.
#     - Raises `HTTPException` with status 400 if file size exceeds 10MB limit.
#     - Raises `HTTPException` with status 500 if Google Drive upload fails.
#     - Raises `DataNotFoundError` if the contribution does not exist.
#     """
#     # 1. verify contribution owner
#     check_contribution_owner(contribution_uid, token_payload.uid, "approve")

#     # 2. verify file type only allow image
#     if not file.content_type.startswith("image/"):
#         raise HTTPException(status_code=400, detail="File type must be an image")

#     # 3. verify file size (10MB max)
#     max_file_size = 10 * 1024 * 1024  # 10MB in bytes
#     file.file.seek(0, 2)  # Move to end of file
#     file_size = file.file.tell()
#     file.file.seek(0)  # Reset to beginning

#     if file_size > max_file_size:
#         raise HTTPException(status_code=400, detail="File size must be less than 10MB")

#     # Get file extension from content type
#     content_type_to_ext = {
#         "image/jpeg": ".jpg",
#         "image/jpg": ".jpg",
#         "image/png": ".png",
#         "image/gif": ".gif",
#         "image/webp": ".webp",
#         "image/bmp": ".bmp",
#         "image/tiff": ".tiff",
#         "image/svg+xml": ".svg",
#     }

#     file_ext = content_type_to_ext.get(
#         file.content_type, ".jpg"
#     )  # Default to .jpg if unknown

#     # 4. upload file to google drive with content_name_banner
#     gdrive_folder_id = get_gdrive_folder_id(contribution_uid)

#     # Create channel_banner filename based on content name with proper extension
#     channel_banner_filename = "channel_banner"

#     # Upload to Google Drive
#     gdrive_result = upload_file_to_gdrive(
#         file, gdrive_folder_id, channel_banner_filename
#     )

#     if not gdrive_result:
#         raise HTTPException(
#             status_code=500, detail="Failed to upload file to Google Drive"
#         )

#     return {
#         "status": "success",
#         "message": f"Course banner uploaded successfully",
#         "data": {
#             "gdrive_file_id": gdrive_result.get("id"),
#             "gdrive_view_link": gdrive_result.get("view_link"),
#             # "r2_uri": r2_uri,
#             "filename": channel_banner_filename,
#             "file_size": file_size,
#         },
#     }


@router.post("/{contribution_uid}/mailing_address", tags=["contribution"])
def mailing_address_update(
    contribution_uid: str,
    payload: ContractMailingAddressData,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Updates the mailing address information for a contribution.

    Functionality:
    - Accepts mailing address data from the contributor.
    - Validates and stores the address information in the contribution record.
    - Enables physical mail delivery for contracts and other documents.
    - Maintains contributor contact information for business correspondence.

    Parameters:
    - contribution_uid: The unique identifier for the contribution whose mailing address is being updated.
    - payload: A `ContractMailingAddressData` object containing the mailing address information.
    - token_payload: Authenticated user data obtained from JWT token verification.

    Usage:
    Used by contributors to provide their mailing address for contract delivery and other correspondence.
    Also used by admins with CONTRIBUTION_MANAGEMENT permission to update address information.
    Required for contributions that involve physical document exchange.
    Called via `POST /contributions/{contribution_uid}/mailing_address`.

    Returns:
    - A dictionary containing:
        - status: Success status
        - message: Confirmation message
        - data: Updated mailing address information

    Error handling:
    - Raises `HTTPException` with status 400 if user is not the contribution owner or an admin.
    - Raises `DatabaseError` if updating the contribution record fails.
    - Raises `DataNotFoundError` if the contribution does not exist.
    """

    # Check if user is admin with CONTRIBUTION_MANAGEMENT permission
    is_admin = verify_permission(token_payload.uid, 0, "CONTRIBUTION_MANAGEMENT")

    # If not admin, verify they are the contribution owner
    if not is_admin:
        check_contribution_owner(contribution_uid, token_payload.uid)

    # 2. prepare mailing address data
    mailing_address_data = {
        "contribution_uid": contribution_uid,
        "address": payload.address,
        "postcode": payload.postcode,
        "recipient_name": payload.recipient_name,
    }

    # 3. check if mailing address already exists for this contribution
    try:
        existing_address = (
            contribution_mail_address_db.select("*")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
    except Exception as e:
        contribution_logger.error(
            f"Failed to check existing mailing address for contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    # 4. update or insert mailing address
    try:
        if existing_address.data:
            # Update existing record
            updated_address = (
                contribution_mail_address_db.update(
                    {
                        "address": payload.address,
                        "postcode": payload.postcode,
                        "recipient_name": payload.recipient_name,
                    }
                )
                .eq("contribution_uid", contribution_uid)
                .execute()
            )
            address_data = updated_address.data[0] if updated_address.data else None
        else:
            # Insert new record
            inserted_address = contribution_mail_address_db.insert(
                mailing_address_data
            ).execute()
            address_data = inserted_address.data[0] if inserted_address.data else None

        if not address_data:
            raise Exception("Failed to save mailing address data")

    except Exception as e:
        contribution_logger.error(
            f"Failed to save mailing address for contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    return {
        "status": "success",
        "message": "Mailing address updated successfully.",
        "data": {
            "address": address_data.get("address"),
            "postcode": address_data.get("postcode"),
            "recipient_name": address_data.get("recipient_name"),
            "created_at": address_data.get("created_at"),
        },
    }


@router.get("/{contribution_uid}/content/thumbnail", tags=["contribution"])
def get_contribution_thumbnail(
    contribution_uid: str,
    filename: str,
    refresh: bool = Query(
        False, description="Force refresh thumbnail from Google Drive"
    ),
):
    """
    Retrieves the thumbnail for a specific file in a contribution.

    Functionality:
    - First checks for custom thumbnail file ({filename}_thumbnail.png) in Google Drive
    - If no custom thumbnail exists, gets auto-generated thumbnail from Google Drive
    - Fetches thumbnail from cache if available (unless refresh=true)
    - Downloads thumbnail from Google Drive if not cached or refresh requested
    - Uploads thumbnail to R2 for future access
    - Returns the thumbnail image as a streaming response

    Parameters:
    - contribution_uid: The unique identifier for the contribution
    - filename: The name of the file whose thumbnail is requested (without _thumbnail.png suffix)
    - refresh: Optional query parameter to force refresh from Google Drive

    Usage:
    Public endpoint for accessing thumbnails of contribution files.
    Supports caching for improved performance.
    Use ?refresh=true to get the latest thumbnail from Google Drive.
    Called via `GET /contributions/{contribution_uid}/content/thumbnail?filename={filename}`.

    Returns:
    - StreamingResponse containing the thumbnail image

    Error handling:
    - Raises `DataNotFoundError` if the contribution or file not found
    - Raises `HTTPException` with status 404 if thumbnail is not found
    - Raises `HTTPException` with status 500 for processing errors
    """
    from .services import get_contribution_file_thumbnail_with_fallback

    try:
        thumbnail_response = get_contribution_file_thumbnail_with_fallback(
            contribution_uid, filename, force_refresh=refresh
        )
        return thumbnail_response
    except HTTPException as e:
        if e.status_code == 404:
            raise HTTPException(status_code=404, detail="Thumbnail not found")
        else:
            raise e
    except Exception as e:
        contribution_logger.error(
            f"Error getting thumbnail for {contribution_uid}/{filename}: {e}"
        )
        raise HTTPException(status_code=500, detail="Failed to retrieve thumbnail")


@router.post("/{contribution_uid}/content/thumbnail/invalidate", tags=["contribution"])
def invalidate_contribution_thumbnail_cache(
    contribution_uid: str,
    filename: Optional[str] = Query(
        None,
        description="Specific filename to invalidate. If not provided, invalidates all thumbnails for the contribution",
    ),
    token_payload: User_Data = Depends(verify_token),
):
    """
    Invalidates the thumbnail cache for a contribution.

    Functionality:
    - Removes cached thumbnails from Redis
    - Can invalidate a specific file's thumbnail or all thumbnails for a contribution
    - Ensures fresh thumbnails are fetched from Google Drive on next request
    - Requires user authentication and ownership verification

    Parameters:
    - contribution_uid: The unique identifier for the contribution
    - filename: Optional specific filename to invalidate cache for
    - token_payload: Authenticated user data

    Usage:
    Used when thumbnails are updated on Google Drive to ensure cache consistency.
    Requires the user to be the owner of the contribution.
    Called via `POST /contributions/{contribution_uid}/content/thumbnail/invalidate`.

    Returns:
    - Dictionary containing:
        - status: Success status
        - message: Confirmation message
        - invalidated_count: Number of cache entries removed

    Error handling:
    - Raises `HTTPException` with status 400 if user is not the contribution owner
    - Raises `DataNotFoundError` if the contribution does not exist
    - Raises `HTTPException` with status 500 for cache operation errors
    """
    from .services import invalidate_thumbnail_cache

    # Verify contribution owner
    check_contribution_owner(contribution_uid, token_payload.uid)

    try:
        invalidated_count = invalidate_thumbnail_cache(contribution_uid, filename)

        if filename:
            message = f"Invalidated thumbnail cache for file '{filename}'"
        else:
            message = f"Invalidated all thumbnail caches for contribution"

        return {
            "status": "success",
            "message": message,
            "invalidated_count": invalidated_count,
        }
    except Exception as e:
        contribution_logger.error(f"Error invalidating thumbnail cache: {e}")
        raise HTTPException(
            status_code=500, detail="Failed to invalidate thumbnail cache"
        )


@router.get("/{contribution_uid}/mailing_address", tags=["contribution"])
def get_mailing_address(
    contribution_uid: str,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Retrieves the stored mailing address information for a contribution.

    Functionality:
    - Fetches the mailing address data from the contribution record.
    - Verifies user permissions to access the address information.
    - Returns complete address details for administrative and shipping purposes.
    - Supports address verification and update workflows.

    Parameters:
    - contribution_uid: The unique identifier for the contribution whose mailing address is being retrieved.
    - token_payload: Authenticated user data obtained from JWT token verification.

    Usage:
    Used by contributors and admins to view stored mailing address information.
    Required for contract delivery, shipping confirmations, and address verification.
    Called via `GET /contributions/{contribution_uid}/mailing_address`.

    Returns:
    - A dictionary containing the complete mailing address information:
        - address: Street address and unit number
        - postcode: ZIP or postal code
        - recipient_name: Name of the recipient
        - created_at: When the address was created/updated
        - send_at: When the contract was mailed (null if not mailed yet)
        - is_mailed: Boolean indicating if the contract has been mailed

    Error handling:
    - Raises `HTTPException` with status 400 if user is not the contribution owner.
    - Raises `DataNotFoundError` if the contribution does not exist.
    - Raises `DatabaseError` if database query fails.
    - Returns empty object if no mailing address has been set.
    """
    is_admin = verify_permission(token_payload.uid, 0, "CONTRIBUTION_MANAGEMENT")

    # If not admin, verify they are the contribution owner
    if not is_admin:
        check_contribution_owner(contribution_uid, token_payload.uid)

    # 2. get the mailing address from the contribution_mail_address table
    try:
        contribution_address = (
            contribution_mail_address_db.select("*")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )

        if not contribution_address.data:
            # Return empty object if no mailing address has been set
            return {
                "status": "success",
                "message": "No mailing address found for this contribution.",
                "data": {},
            }

        address_data = contribution_address.data[0]

        return {
            "status": "success",
            "message": "Mailing address retrieved successfully.",
            "data": {
                "address": address_data.get("address"),
                "postcode": address_data.get("postcode"),
                "recipient_name": address_data.get("recipient_name"),
                "created_at": address_data.get("created_at"),
                "send_at": address_data.get("send_at"),
                "is_mailed": address_data.get("send_at") is not None,
            },
        }

    except Exception as e:
        contribution_logger.error(
            f"Failed to get mailing address for contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError


@router.post("/{contribution_uid}/contract/mailed", tags=["contribution"])
def contract_mailed(
    contribution_uid: str,
    token_payload: User_Data = Depends(verify_token),
):
    """
    Marks the contract for a contribution as mailed.

    Functionality:
    - Updates the contribution_mail_address record to indicate that the contract has been mailed.
    - Sets the `send_at` timestamp to the current time.
    - Allows tracking of contract mailing status for administrative purposes.

    Parameters:
    - contribution_uid: The unique identifier for the contribution whose contract is being marked as mailed.
    - token_payload: Authenticated user data obtained from JWT token verification.

    Usage:
    Used by admins or authorized personnel to update the mailing status of contracts.
    Requires CONTRIBUTION_MANAGEMENT permission.
    Called via `POST /contributions/{contribution_uid}/contract/mailed`.

    Returns:
    - A dictionary containing:
        - status: Success status
        - message: Confirmation message indicating the contract has been marked as mailed
        - data: Mailing information including send_at timestamp

    Error handling:
    - Raises `PermissionDeniedError` if user lacks CONTRIBUTION_MANAGEMENT permission.
    - Raises `DataNotFoundError` if the contribution or mailing address does not exist.
    - Raises `DatabaseError` if updating the mailing address record fails.
    - Raises `HTTPException` with status 400 if contract was already marked as mailed.

    Note:
    This endpoint is used to track the physical mailing of contracts to contributors.
    """
    # 1. verify admin permission
    if not verify_permission(token_payload.uid, 0, "CONTRIBUTION_MANAGEMENT"):
        raise general_errors.PermissionDeniedError

    # 2. check if contribution exists
    try:
        contribution_response = (
            course_contribution_db.select("contribution_uid")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
    except Exception as e:
        contribution_logger.error(
            f"Failed to retrieve contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    if not contribution_response.data:
        raise general_errors.DataNotFoundError

    # 3. check if mailing address exists and get current status
    try:
        mailing_address_response = (
            contribution_mail_address_db.select("id, send_at")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
    except Exception as e:
        contribution_logger.error(
            f"Failed to retrieve mailing address for {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    if not mailing_address_response.data:
        raise HTTPException(
            status_code=400,
            detail="No mailing address found for this contribution. Please set mailing address first.",
        )

    mailing_record = mailing_address_response.data[0]

    # 4. check if already marked as mailed
    if mailing_record.get("send_at") is not None:
        raise HTTPException(
            status_code=400, detail="Contract has already been marked as mailed."
        )

    # 5. update the mailing address record to mark contract as mailed
    try:
        updated_record = (
            contribution_mail_address_db.update(
                {"send_at": datetime.now(timezone.utc).isoformat()}
            )
            .eq("contribution_uid", contribution_uid)
            .execute()
        )

        if not updated_record.data:
            raise Exception("Failed to update mailing record")

        updated_data = updated_record.data[0]

    except Exception as e:
        contribution_logger.error(
            f"Failed to mark contract as mailed for {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    return {
        "status": "success",
        "message": "Contract has been marked as mailed successfully.",
        "data": {
            "contribution_uid": contribution_uid,
            "send_at": updated_data.get("send_at"),
        },
    }


"""
generate google drive folder session upload link -
get and upload google drive file info realtime done
read google sheet data  done
update google sheet data done 
generate contract and available for download ++
notify 冠辰 for contract mailing ++ 
allow 冠辰 for contract upload to google drive done
disable the edit permission for the google drive folder done
update for better process displaying ++ 


"""
