import requests
from pydantic import Field
import hmac
import hashlib
import time
import base64
import json

from app.utils.config import config
from app.utils.logger import logger
from app.utils.supabase import contents_db, course_contribution_db

from app.utils import errors as general_errors

stream_logger = logger.getChild("stream")


def list_all_videos():

    list_endpoint = f"https://api.cloudflare.com/client/v4/accounts/{config.CLOUDFLARE_ACCOUNT_ID}/stream/"

    request_headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.CLOUDFLARE_STREAM_API_KEY}",
    }

    response = requests.get(list_endpoint, headers=request_headers)

    # print(response.json())

    return response.json()


def get_direct_upload_link_tus(
    group_id: int,
    course_id: int,
    content_id: int,
    upload_length: int,
    max_duration_seconds: int = config.CLOUDFLARE_MAX_DURATION_SECONDS,
):
    get_upload_link_endpoint = f"https://api.cloudflare.com/client/v4/accounts/{config.CLOUDFLARE_ACCOUNT_ID}/stream?direct_user=true"

    now = time.strftime("%Y%m%d", time.localtime())
    video_title = f"{content_id}-G{group_id}-C{course_id}-{now}"

    meta_data = {
        "course_id": str(course_id),
        "name": video_title,
        "group_id": str(group_id),
        "maxDurationSeconds": str(max_duration_seconds),
    }

    base64_video_title = base64.b64encode(video_title.encode()).decode()
    base64_max_duration_seconds = base64.b64encode(
        str(max_duration_seconds).encode()
    ).decode()
    # Fix: Encode meta_data as JSON once, not double-encoded
    base64_meta_data = base64.b64encode(json.dumps(meta_data).encode()).decode()

    # print(base64_meta_data, type(base64_meta_data))
    # print(meta_data, type(meta_data))
    request_headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.CLOUDFLARE_STREAM_API_KEY}",
        "Tus-Resumable": "1.0.0",
        "Upload-Length": str(upload_length),
        "Upload-Metadata": f"name {base64_video_title}, maxDurationSeconds {base64_max_duration_seconds}, meta {base64_meta_data}, requiresignedurls",
    }

    try:
        response = requests.post(get_upload_link_endpoint, headers=request_headers)

    except Exception as e:
        stream_logger.error(f"UPLOAD_LINK: Failed to POST: {e}")
        raise general_errors.RequestsPostError

    status = response.status_code

    if status == 413:
        stream_logger.error(
            f"Failed to get upload link with tus: {response.status_code}"
        )
        stream_logger.error(
            f"Cloudflare Stream: File too large or no storage available"
        )
        raise general_errors.GetUploadLinkError

    if status != 201:
        stream_logger.error(
            f"Failed to get upload link with tus: {response.status_code}"
        )
        stream_logger.error(f"Failed to get upload link with tus: {response.headers}")
        raise general_errors.GetUploadLinkError

    response_header = dict(response.headers)
    video_id = response_header.get("stream-media-id")
    upload_url = response_header.get("Location")

    response = {"upload_link": upload_url, "uid": video_id}
    return response


def get_direct_upload_link(
    group_id: int,
    course_id: int,
    title: str,
    max_duration_seconds: int = config.CLOUDFLARE_MAX_DURATION_SECONDS,
):

    get_upload_link_endpoint = f"https://api.cloudflare.com/client/v4/accounts/{config.CLOUDFLARE_ACCOUNT_ID}/stream/direct_upload"

    request_headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.CLOUDFLARE_STREAM_API_KEY}",
    }

    request_body = {
        "maxDurationSeconds": max_duration_seconds,
        "creator": str(group_id),
        "meta": {"course_id": str(course_id), "title": title, "name": title},
        # "allowedOrigins": [
        #     "https://talks.kmt.studio",
        #     "http://localhost:3000"
        # ],
        "requireSignedURLs": True,
    }

    try:
        response = requests.post(
            get_upload_link_endpoint, headers=request_headers, json=request_body
        )

    except Exception as e:
        stream_logger.error(f"UPLOAD_LINK: Failed to POST: {e}")
        raise general_errors.RequestsPostError

    status = response.status_code
    if status != 200:
        stream_logger.error(f"Failed to get upload link: {response.json()}")
        raise general_errors.GetUploadLinkError

    # print(response.json())
    upload_url = response.json().get("result").get("uploadURL")
    uid = response.json().get("result").get("uid")

    response = {"upload_link": upload_url, "uid": uid}
    return response


def get_video_info(video_id: str):

    get_video_info_endpoint = f"https://api.cloudflare.com/client/v4/accounts/{config.CLOUDFLARE_ACCOUNT_ID}/stream/{video_id}"

    request_headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.CLOUDFLARE_STREAM_API_KEY}",
    }

    response = requests.get(get_video_info_endpoint, headers=request_headers)

    # print(response.json())

    return response.json()


def verify_webhook_signature(timestamp: str, signature: str, body: bytes) -> bool:
    # Step 2: 創建簽名源字符串
    signature_source_string = f"{timestamp}.{body.decode('utf-8')}"

    # print(signature_source_string)
    # Step 3: 使用 HMAC-SHA256 計算簽名
    expected_signature = hmac.new(
        key=config.CLOUDFLARE_STREAM_WEBHOOK_SECRET.encode(),
        msg=signature_source_string.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).hexdigest()

    # print(expected_signature)
    # Step 4: 比較簽名
    return hmac.compare_digest(expected_signature, signature)


def get_signed_video_link(video_id: str):

    # get token with /token endpoint
    get_signed_token_endpoint = f"https://api.cloudflare.com/client/v4/accounts/{config.CLOUDFLARE_ACCOUNT_ID}/stream/{video_id}/token"

    request_headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.CLOUDFLARE_STREAM_API_KEY}",
    }

    expires_at = int(time.time()) + config.CLOUDFLARE_STREAM_VIDEO_EXPIRATION_SECONDS

    request_body = {"exp": expires_at, "downloadable": False}

    token_response = requests.post(
        get_signed_token_endpoint, headers=request_headers, json=request_body
    )

    if token_response.status_code != 200:
        stream_logger.error(f"Failed to get signed link: {token_response.json()}")
        raise general_errors.GetSignedURLsError

    signed_token = token_response.json().get("result").get("token")

    signed_uri = (
        f"{config.CLOUDFLARE_STREAM_SUB_DOMAIN}/{signed_token}/manifest/video.m3u8"
    )

    thumbnail_uri = f"{config.CLOUDFLARE_STREAM_SUB_DOMAIN}/{signed_token}/thumbnails/thumbnail.jpg?time=1s"

    response = {
        "signed_uri": signed_uri,
        "expires_at": expires_at,
        "thumbnail_uri": thumbnail_uri,
    }

    return response


def hook_update_video_status(payload: dict) -> bool:

    video_id = payload.get("uid")
    status = payload.get("status").get("state")
    ready_to_stream = payload.get("readyToStream")
    readyToStreamAt = payload.get("readyToStreamAt")

    # check if the video is already available
    try:
        video_status = contents_db.select("status").eq("data", video_id).execute().data
    except Exception as e:
        stream_logger.error(f"Failed to get video status: {e}")
        return False

    # if the video is not found in the database
    # return False
    if len(video_status) == 0:
        stream_logger.error(f"Video {video_id} not found in database")
        return False

    # if the video is already available
    # return True
    if video_status[0].get("status") == "available":
        stream_logger.info(f"Video {video_id} already available")
        return True

    stream_logger.info(
        f"Video {video_id} status: {status} readyToStream: {ready_to_stream}"
    )

    if status == "error":
        stream_logger.error(
            f"Video {video_id} failed to process, with error: {payload.get('status').get('errorReasonCode')}"
        )
        try:
            # Get content_id before updating status
            content_data = contents_db.select("id").eq("data", video_id).execute().data
            if len(content_data) > 0:
                content_id = content_data[0].get("id")

                # Update video status to error
                contents_db.update(
                    {
                        "status": "error",
                        "err_code": payload.get("status").get("errReasonCode"),
                    }
                ).eq("data", video_id).execute()

                # Update contribution course status if needed
                update_contribution_video_status(str(content_id))
            else:
                stream_logger.error(f"Content not found for video_id: {video_id}")

        except Exception as e:
            stream_logger.error(f"Failed to update video status: {e}")

        return False

    if status == "ready" and ready_to_stream == True:

        try:
            max_duration_seconds = payload.get("maxDurationSeconds")
            # Get content_id before updating status
            content_data = contents_db.select("id").eq("data", video_id).execute().data
            if len(content_data) == 0:
                stream_logger.error(f"Content not found for video_id: {video_id}")
                return False

            content_id = content_data[0].get("id")

            # Update video status
            contents_db.update(
                {
                    "status": "available",
                    "max_duration_seconds": f"{max_duration_seconds}",
                    "ready_to_stream_at": readyToStreamAt,
                }
            ).eq("data", video_id).execute()

            # Update contribution course status if needed
            update_contribution_video_status(str(content_id))

        except Exception as e:
            stream_logger.error(f"Failed to update video status: {e}")
            return False

        return True

    return False


def update_contribution_video_status(content_id: str) -> bool:
    # check if the video is a contribution video
    # if the video belongs to a contribution course
    # and the course is in process_pending, update to processing
    # if all the videos in the contribution course are available or processing
    # update the course status to release_pending
    # if any of the videos in the contribution course is error
    # update the course status to error
    # return the current status at the end
    try:
        # get course_id by content_id
        course_data = (
            contents_db.select("course_id, status").eq("id", content_id).execute()
        )
        if len(course_data.data) == 0:
            return True

        content_status = course_data.data[0].get("status")
        course_id = course_data.data[0].get("course_id")
    except Exception as e:
        stream_logger.error(f"Failed to get course_id: {e}")
        return False

    try:
        course_contribution_status = (
            course_contribution_db.select("course_id, status")
            .eq("course_id", course_id)
            .execute()
        )
        # return true if it is not a contribution course
        if len(course_contribution_status.data) == 0:
            return True

        current_course_status = course_contribution_status.data[0].get("status")
        # only process if course is in process_pending or processing status
        if current_course_status not in ["process_pending", "processing"]:
            return True

    except Exception as e:
        stream_logger.error(f"Failed to get course contribution status: {e}")
        return False

    # if course is in process_pending and this video is now processing, update course to processing
    if current_course_status == "process_pending":
        try:
            course_contribution_db.update({"status": "processing"}).eq(
                "course_id", course_id
            ).execute()
            stream_logger.info(f"Updated course {course_id} status to processing")
        except Exception as e:
            stream_logger.error(f"Failed to update course status to processing: {e}")
            return False

    # get all videos in the course to check overall status with retry for race condition handling
    max_retries = 3
    for attempt in range(max_retries):
        try:
            # Get current course status to ensure we're still in valid state
            current_course_check = (
                course_contribution_db.select("status")
                .eq("course_id", course_id)
                .execute()
            )

            if len(current_course_check.data) == 0:
                return True

            current_status = current_course_check.data[0].get("status")

            # Only proceed if still in processing state
            if current_status not in ["processing", "process_pending"]:
                stream_logger.info(
                    f"Course {course_id} already in final state: {current_status}"
                )
                return True

            all_videos = (
                contents_db.select("id, status").eq("course_id", course_id).execute()
            )
            if len(all_videos.data) == 0:
                return True

            video_statuses = [video.get("status") for video in all_videos.data]
            new_course_status = None

            # if any video has error status, update course to error
            if "error" in video_statuses:
                new_course_status = "error"
                log_message = (
                    f"Updated course {course_id} status to error due to video error"
                )

            # if all videos are available, update course to release_pending
            elif all(status == "available" for status in video_statuses):
                new_course_status = "release_pending"
                log_message = f"Updated course {course_id} status to release_pending - all videos available"

            # Only update if we determined a new status
            if new_course_status:
                try:
                    # Use conditional update to prevent race conditions
                    update_result = (
                        course_contribution_db.update({"status": new_course_status})
                        .eq("course_id", course_id)
                        .eq(
                            "status", current_status
                        )  # Only update if status hasn't changed
                        .execute()
                    )

                    # Check if update was successful (row was actually updated)
                    if hasattr(update_result, "data") and len(update_result.data) > 0:
                        stream_logger.info(log_message)
                        return True
                    elif attempt < max_retries - 1:
                        # Status was changed by another process, retry
                        stream_logger.info(
                            f"Course status changed during update, retrying... (attempt {attempt + 1})"
                        )
                        continue
                    else:
                        stream_logger.warning(
                            f"Failed to update course status after {max_retries} attempts - likely updated by another process"
                        )
                        return True

                except Exception as e:
                    if attempt < max_retries - 1:
                        stream_logger.warning(
                            f"Database error on attempt {attempt + 1}, retrying: {e}"
                        )
                        continue
                    else:
                        stream_logger.error(
                            f"Failed to update course status after {max_retries} attempts: {e}"
                        )
                        return False

            # No status change needed
            return True

        except Exception as e:
            if attempt < max_retries - 1:
                stream_logger.warning(
                    f"Error getting course videos data on attempt {attempt + 1}, retrying: {e}"
                )
                continue
            else:
                stream_logger.error(
                    f"Failed to get course videos data after {max_retries} attempts: {e}"
                )
                return False

    return True


def stream_get_video_process_status(video_id: str):

    get_video_process_status_endpoint = f"https://api.cloudflare.com/client/v4/accounts/{config.CLOUDFLARE_ACCOUNT_ID}/stream/{video_id}"

    request_headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.CLOUDFLARE_STREAM_API_KEY}",
    }

    video_data = requests.get(
        get_video_process_status_endpoint, headers=request_headers
    )

    status_data = video_data.json().get("result").get("status")

    state = status_data.get("state")

    if state == "error":
        error_code = status_data.get("errorReasonCode")
        error_message = status_data.get("errorReasonText")
        response = [state, error_code, error_message]
        return response

    complete_percent = status_data.get("pctComplete")

    db_content_status = contents_db.select("status").eq("data", video_id).execute().data

    if db_content_status[0].get("status") == "upload_pending":
        if state == "inprogress" or state == "queued":
            contents_db.update({"status": "processing"}).eq("data", video_id).execute()

    response = [state, complete_percent]

    return response


def upload_caption(vtt_file, video_id, language):
    caption_upload_endpoint = f"https://api.cloudflare.com/client/v4/accounts/{config.CLOUDFLARE_ACCOUNT_ID}/stream/{video_id}/captions/{language}"

    request_headers = {
        "Authorization": f"Bearer {config.CLOUDFLARE_STREAM_API_KEY}",
    }

    try:
        # the file are come from fastapi upload file
        # and should be upload via put method
        files = {"file": (vtt_file.filename, vtt_file.file, "text/vtt")}

        response = requests.put(
            caption_upload_endpoint, headers=request_headers, files=files
        )

    except Exception as e:
        stream_logger.error(f"Failed to upload caption: {e}")
        raise general_errors.CaptionUploadError

    if response.status_code != 200:
        stream_logger.error(f"Failed to upload caption: {response.json()}")
        raise general_errors.CaptionUploadError

    return response.json()


def get_available_caption(video_id):
    caption_query_endpoint = f"https://api.cloudflare.com/client/v4/accounts/{config.CLOUDFLARE_ACCOUNT_ID}/stream/{video_id}/captions"
    stream_logger.info(caption_query_endpoint)

    request_headers = {
        "Authorization": f"Bearer {config.CLOUDFLARE_STREAM_API_KEY}",
    }

    try:
        response = requests.get(caption_query_endpoint, headers=request_headers)
    except Exception as e:
        stream_logger.error(f"Failed to get available caption: {e}")
        raise general_errors.CaptionQueryError

    if response.status_code != 200:
        stream_logger.error(f"Failed to get available caption: {response.json()}")
        raise general_errors.CaptionQueryError

    if response.json().get("success") == False:
        stream_logger.error(f"Failed to get available caption: {response.json()}")
        raise general_errors.CaptionQueryError

    return response.json()


def delete_video(video_id: str):
    delete_video_endpoint = f"https://api.cloudflare.com/client/v4/accounts/{config.CLOUDFLARE_ACCOUNT_ID}/stream/{video_id}"

    request_headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.CLOUDFLARE_STREAM_API_KEY}",
    }

    response = requests.delete(delete_video_endpoint, headers=request_headers)
    # print(response)

    stream_logger.debug(response)

    if response.status_code != 200:
        stream_logger.error(f"Failed to delete video: {response.json()}")
        raise general_errors.VideoDeleteError

    return True


# def get_caption(video_id, language):
#     caption_upload_endpoint = f"https://api.cloudflare.com/client/v4/accounts/{config.CLOUDFLARE_ACCOUNT_ID}/stream/{video_id}/captions/{language}/vtt"

#     request_headers = {
#         "Authorization": f"Bearer {config.CLOUDFLARE_STREAM_API_KEY}",
#     }

#     try:
#         response = requests.get(caption_upload_endpoint, headers=request_headers)
#         stream_logger.info(response)
#     except Exception as e:
#         stream_logger.error(f"Failed to get caption: {e}")
#         raise general_errors.CaptionUploadError

#     if response.status_code != 200:
#         # stream_logger.error(f"Failed to get caption: {response}")
#         raise general_errors.CaptionUploadError

#     return response


def delete_caption_file(video_id, language):

    pass
