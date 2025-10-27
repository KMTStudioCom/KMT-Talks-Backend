from time import sleep
import json
import io
import csv
import re
import asyncio
import aiofiles
import aiohttp
import base64
from typing import Dict, List, Optional, Union, Literal
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload
import os
import yt_dlp
from google.oauth2 import service_account
from google.cloud import tasks_v2
from PIL import Image, ImageDraw, ImageFont
from app.utils.og_token import generate_og_url
from app.utils.config import config
import requests
import tempfile


from app.utils.gdrive import get_gdrive_service
from app.utils.supabase import (
    course_contribution_db,
    groups_db,
    user_roles_db,
    tutor_info_db,
)
from app.utils import errors as general_errors
from app.utils.errors import *
from app.utils.config import config
from app.utils.logger import logger
from app.utils.banner import generate_banner_image
from app.utils.og_banner import generate_course_og_banner, create_og_banner
from app.utils.redis import redis_instance
from fastapi.responses import StreamingResponse

from app.endpoints.groups.schemas import (
    Group_Creation_Data,
    Group_data,
)

from app.endpoints.groups.services import (
    update_group_tags,
    get_group_tags_by_group_id,
)

from app.endpoints.courses.services import get_course_tutors_by_course_id

from .schemas import File_Upload_Data, Gdrive_sheet_Data_List

contribution_logger = logger.getChild("contribution")

FONT_PATH = "app/assets/fonts/NotoSansTC-Black.ttf"
BACKGROUND_PATH = "app/endpoints/contribution/background.png"

# Constants
YOUTUBE_API_MAX_RESULTS = 50
YOUTUBE_API_DELAY = 1  # seconds
YOUTUBE_BATCH_SIZE = 50

CONTRACT_STATUS_RESTRICTED_STATES = {"pending", "approve", "reject"}
CONTRACT_STATUS_ALIASES = {"not_signed": "generated"}


def _normalize_contract_status_value(value: str) -> Optional[str]:
    normalized = value.strip().lower()
    normalized = CONTRACT_STATUS_ALIASES.get(normalized, normalized)
    if normalized in {"not_generated", "generated", "signed", "none"}:
        return normalized
    return None


def _determine_contract_status(contribution: dict) -> Optional[str]:
    contribution_status = (contribution.get("status") or "").lower()
    if contribution_status in CONTRACT_STATUS_RESTRICTED_STATES:
        return None

    unsigned_link = contribution.get("contract_unsigned_pdf_download_link")
    signed_link = contribution.get("contract_signed_pdf_download_link")

    if unsigned_link and signed_link:
        return "signed"
    if unsigned_link and not signed_link:
        return "generated"
    if not unsigned_link and not signed_link:
        return "not_generated"
    if signed_link and not unsigned_link:
        # Signed link without unsigned link should still be treated as signed.
        return "signed"
    return "not_generated"


def _build_contract_status_clause(contract_status_value: str) -> Optional[str]:
    if contract_status_value == "none":
        return "status.in.(pending,approve,reject)"

    base_conditions = ["status.not.in.(pending,approve,reject)"]

    if contract_status_value == "not_generated":
        base_conditions.extend(
            [
                "contract_signed_pdf_download_link.is.null",
                "contract_unsigned_pdf_download_link.is.null",
            ]
        )
    elif contract_status_value == "generated":
        base_conditions.extend(
            [
                "contract_unsigned_pdf_download_link.not.is.null",
                "contract_signed_pdf_download_link.is.null",
            ]
        )
    elif contract_status_value == "signed":
        base_conditions.extend(
            [
                "contract_unsigned_pdf_download_link.not.is.null",
                "contract_signed_pdf_download_link.not.is.null",
            ]
        )
    else:
        return None

    if len(base_conditions) == 1:
        return base_conditions[0]
    return f"and({','.join(base_conditions)})"


def _extract_video_id_from_url(url: str) -> str:
    """
    Extract video ID from YouTube URL.

    Args:
        url: YouTube video URL

    Returns:
        Video ID string

    Raises:
        HTTPException: If URL format is invalid
    """
    # Handle different YouTube URL formats
    patterns = [
        r"(?:v=|/)([0-9A-Za-z_-]{11}).*",
        r"(?:embed/)([0-9A-Za-z_-]{11})",
        r"(?:watch\?v=)([0-9A-Za-z_-]{11})",
    ]

    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)

    raise InvalidPayloadError


def _extract_playlist_id_from_url(url: str) -> Optional[str]:
    """
    Extract playlist ID from YouTube URL.

    Args:
        url: YouTube URL

    Returns:
        Playlist ID if found, None otherwise
    """
    match = re.search(r"list=([0-9A-Za-z_-]+)", url)
    return match.group(1) if match else None


def _get_best_thumbnail_url(thumbnails: Dict) -> str:
    """
    Get the best available thumbnail URL from YouTube thumbnails.

    Args:
        thumbnails: Thumbnails dict from YouTube API

    Returns:
        Best available thumbnail URL
    """
    for quality in ["maxres", "high", "medium", "default"]:
        if quality in thumbnails:
            return thumbnails[quality]["url"]
    return ""


def _create_video_metadata(video_id: str, snippet: Dict, order: int = 1) -> Dict:
    """
    Create standardized video metadata from YouTube API response.

    Args:
        video_id: YouTube video ID
        snippet: Video snippet from YouTube API
        order: Video order in playlist (default: 1)

    Returns:
        Standardized video metadata dict
    """
    thumbnails = snippet.get("thumbnails", {})

    return {
        "video_order": order,
        "video_id": video_id,
        "video_title": snippet.get("title", ""),
        "video_description": snippet.get("description", ""),
        "video_thumbnail": _get_best_thumbnail_url(thumbnails),
    }


def _fetch_video_details(youtube_service, video_ids: List[str]) -> Dict[str, Dict]:
    """
    Fetch video details for multiple video IDs.

    Args:
        youtube_service: YouTube API service instance
        video_ids: List of video IDs to fetch

    Returns:
        Dict mapping video IDs to their details

    Raises:
        HTTPException: If API request fails
    """
    video_details_map = {}

    for i in range(0, len(video_ids), YOUTUBE_BATCH_SIZE):
        batch_ids = video_ids[i : i + YOUTUBE_BATCH_SIZE]

        try:
            video_request = youtube_service.videos().list(
                part="snippet", id=",".join(batch_ids)
            )
            video_response = video_request.execute()

            for item in video_response.get("items", []):
                video_id = item.get("id")
                snippet = item.get("snippet", {})
                video_details_map[video_id] = snippet

            # Rate limiting
            if i + YOUTUBE_BATCH_SIZE < len(video_ids):
                sleep(YOUTUBE_API_DELAY)

        except HttpError as e:
            raise QueryError

    return video_details_map


def _fetch_single_video_details(youtube_service, video_id: str) -> Dict:
    """
    Fetch details for a single video.

    Args:
        youtube_service: YouTube API service instance
        video_id: Video ID to fetch

    Returns:
        Video metadata dict

    Raises:
        HTTPException: If video not found or API request fails
    """
    try:
        video_request = youtube_service.videos().list(part="snippet", id=video_id)
        video_response = video_request.execute()

        if not video_response.get("items"):
            raise DataNotFoundError

        item = video_response["items"][0]
        snippet = item.get("snippet", {})

        return _create_video_metadata(video_id, snippet, 1)

    except HttpError as e:
        error_details = json.loads(e.content.decode("utf-8"))
        error_reason = (
            error_details.get("error", {}).get("errors", [{}])[0].get("reason")
        )

        if error_reason == "videoNotFound":
            raise DataNotFoundError
        raise QueryError


def _fetch_playlist_video_ids(youtube_service, playlist_id: str) -> List[str]:
    """
    Fetch all video IDs from a YouTube playlist.

    Args:
        youtube_service: YouTube API service instance
        playlist_id: Playlist ID to fetch from

    Returns:
        List of video IDs in playlist order

    Raises:
        HTTPException: If playlist not found or API request fails
    """
    video_ids = []
    next_page_token = None

    while True:
        try:
            playlist_request = youtube_service.playlistItems().list(
                part="snippet",
                playlistId=playlist_id,
                maxResults=YOUTUBE_API_MAX_RESULTS,
                pageToken=next_page_token,
            )
            playlist_response = playlist_request.execute()

        except HttpError as e:
            error_details = json.loads(e.content.decode("utf-8"))
            error_reason = (
                error_details.get("error", {}).get("errors", [{}])[0].get("reason")
            )

            if error_reason == "playlistNotFound":
                raise DataNotFoundError
            raise QueryError

        for item in playlist_response.get("items", []):
            resource_id = item.get("snippet", {}).get("resourceId", {})
            if resource_id.get("kind") == "youtube#video":
                video_ids.append(resource_id["videoId"])

        next_page_token = playlist_response.get("nextPageToken")
        if not next_page_token:
            break

    return video_ids


def get_youtube_playlist_videos(youtube_playlist_link: str) -> Dict:
    """
    Fetches video metadata from a YouTube playlist or single video link.

    Args:
        youtube_playlist_link: YouTube URL (playlist or single video)

    Returns:
        Dict containing:
            - video_count: Number of videos
            - videos: List of video metadata dicts

    Raises:
        HTTPException: If URL is invalid, content not found, or API errors occur
    """
    youtube = build("youtube", "v3", developerKey=config.GOOGLE_YOUTUBE_API_KEY)

    # Check if URL contains a playlist
    playlist_id = _extract_playlist_id_from_url(youtube_playlist_link)

    if playlist_id:
        # Handle playlist
        video_ids = _fetch_playlist_video_ids(youtube, playlist_id)

        if not video_ids:
            return {"video_count": 0, "videos": []}

        video_details_map = _fetch_video_details(youtube, video_ids)

        videos = []
        for order, video_id in enumerate(video_ids, 1):
            if video_id in video_details_map:
                snippet = video_details_map[video_id]
                video_metadata = _create_video_metadata(video_id, snippet, order)
                videos.append(video_metadata)

        return {
            "video_count": len(videos),
            "videos": videos,
        }

    else:
        # Handle single video
        video_id = _extract_video_id_from_url(youtube_playlist_link)
        video_metadata = _fetch_single_video_details(youtube, video_id)

        return {
            "video_count": 1,
            "videos": [video_metadata],
        }


def _get_public_thumbnail_url(file_id: str, size: str = "w800-h600") -> Optional[str]:
    """
    Generate a public thumbnail URL for a Google Drive file.

    Args:
        file_id: Google Drive file ID
        size: Thumbnail size (default: w800-h600)

    Returns:
        Public thumbnail URL or None if file_id is empty
    """
    if not file_id:
        return None
    return f"https://drive.google.com/thumbnail?id={file_id}&sz={size}"


def get_contribution_file_thumbnail(
    contribution_uid: str, filename: str
) -> StreamingResponse:
    """
    Get thumbnail for a specific file in a contribution with caching support.

    Args:
        contribution_uid: The contribution identifier
        filename: The filename to get thumbnail for

    Returns:
        StreamingResponse with the thumbnail image

    Raises:
        DataNotFoundError: If contribution or file not found
        Exception: For other processing errors
    """
    cache_key = f"thumbnail:{contribution_uid}:{filename}"

    try:
        # Check cache first
        cached_thumbnail = redis_instance.get(cache_key)
        if cached_thumbnail:
            contribution_logger.info(
                f"Serving thumbnail from cache for {contribution_uid}/{filename}"
            )
            return StreamingResponse(
                io.BytesIO(cached_thumbnail),
                media_type="image/jpeg",
                headers={"Cache-Control": "public, max-age=3600"},
            )

        # Get thumbnail from Google Drive
        thumbnail_data = _get_thumbnail_from_gdrive(contribution_uid, filename)

        if thumbnail_data:
            # Cache the thumbnail for 2 minutes
            redis_instance.setex(cache_key, 120, thumbnail_data)

            # Also upload to R2 for permanent storage
            _upload_thumbnail_to_r2(contribution_uid, filename, thumbnail_data)

            contribution_logger.info(
                f"Serving fresh thumbnail for {contribution_uid}/{filename}"
            )
            return StreamingResponse(
                io.BytesIO(thumbnail_data),
                media_type="image/jpeg",
                headers={"Cache-Control": "public, max-age=3600"},
            )
        else:
            raise general_errors.DataNotFoundError

    except Exception as e:
        contribution_logger.error(
            f"Error getting thumbnail for {contribution_uid}/{filename}: {e}"
        )
        raise


def _get_thumbnail_from_gdrive(contribution_uid: str, filename: str) -> Optional[bytes]:
    """
    Get thumbnail from Google Drive for a specific file.

    Args:
        contribution_uid: The contribution identifier
        filename: The filename to get thumbnail for

    Returns:
        Thumbnail image data as bytes, or None if not found
    """
    try:
        # Get contribution data
        contribution_response = (
            course_contribution_db.select("google_drive_folder_id")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )

        if not contribution_response.data:
            raise general_errors.DataNotFoundError

        folder_id = contribution_response.data[0].get("google_drive_folder_id")
        if not folder_id:
            raise general_errors.DataNotFoundError

        gdrive_service = get_gdrive_service()
        if not gdrive_service:
            raise Exception("Failed to get Google Drive service")

        # Get all files in the folder
        drive_files_list = (
            gdrive_service.files()
            .list(
                q=f"'{folder_id}' in parents and trashed = false",
                fields="files(id, name, mimeType)",
                supportsAllDrives=True,
                includeItemsFromAllDrives=True,
            )
            .execute()
            .get("files", [])
        )

        # First, try to find custom thumbnail
        custom_thumbnail_id = _find_thumbnail_file(filename, drive_files_list)

        if custom_thumbnail_id:
            # Download custom thumbnail
            thumbnail_data = _download_gdrive_thumbnail(
                gdrive_service, custom_thumbnail_id
            )
            if thumbnail_data:
                return thumbnail_data

        # If no custom thumbnail, try to find the video file and get its auto-generated thumbnail
        video_file_id = None
        for drive_file in drive_files_list:
            if drive_file.get("name") == filename and _is_video_file(drive_file):
                video_file_id = drive_file.get("id")
                break

        if video_file_id:
            # Download auto-generated thumbnail from Google Drive
            thumbnail_data = _download_gdrive_thumbnail(gdrive_service, video_file_id)
            if thumbnail_data:
                return thumbnail_data

        return None

    except Exception as e:
        contribution_logger.error(f"Error getting thumbnail from Google Drive: {e}")
        return None


def _get_thumbnail_from_gdrive_with_fallback(
    contribution_uid: str, filename: str
) -> Optional[bytes]:
    """
    Get thumbnail from Google Drive with fallback logic for when custom thumbnail doesn't exist.

    This function implements the specific logic requested:
    1. First tries to get custom thumbnail ({filename}_thumbnail.png)
    2. If no custom thumbnail exists, gets auto-generated thumbnail from Google Drive

    Args:
        contribution_uid: The contribution identifier
        filename: The base filename (without _thumbnail.png suffix)

    Returns:
        Thumbnail image data as bytes, or None if not found
    """
    try:
        # Get contribution data
        contribution_response = (
            course_contribution_db.select("google_drive_folder_id")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )

        if not contribution_response.data:
            raise general_errors.DataNotFoundError

        folder_id = contribution_response.data[0].get("google_drive_folder_id")
        if not folder_id:
            raise general_errors.DataNotFoundError

        gdrive_service = get_gdrive_service()
        if not gdrive_service:
            raise Exception("Failed to get Google Drive service")

        # Get all files in the folder
        drive_files_list = (
            gdrive_service.files()
            .list(
                q=f"'{folder_id}' in parents and trashed = false",
                fields="files(id, name, mimeType)",
                supportsAllDrives=True,
                includeItemsFromAllDrives=True,
            )
            .execute()
            .get("files", [])
        )

        # Step 1: First, try to find custom thumbnail file ({filename}_thumbnail.png)
        custom_thumbnail_id = _find_thumbnail_file(filename, drive_files_list)

        if custom_thumbnail_id:
            contribution_logger.info(f"Found custom thumbnail for {filename}")
            # Download custom thumbnail
            thumbnail_data = _download_gdrive_thumbnail(
                gdrive_service, custom_thumbnail_id
            )
            if thumbnail_data:
                return thumbnail_data

        # Step 2: If no custom thumbnail, try to find the video file and get its auto-generated thumbnail from Google Drive
        contribution_logger.info(
            f"No custom thumbnail found for {filename}, trying auto-generated thumbnail from Google Drive"
        )

        video_file_id = None
        for drive_file in drive_files_list:
            if drive_file.get("name") == filename and _is_video_file(drive_file):
                video_file_id = drive_file.get("id")
                break

        if video_file_id:
            contribution_logger.info(
                f"Found video file {filename}, getting auto-generated thumbnail from Google Drive"
            )
            # Download auto-generated thumbnail from Google Drive
            thumbnail_data = _download_gdrive_thumbnail(gdrive_service, video_file_id)
            if thumbnail_data:
                return thumbnail_data

        contribution_logger.warning(
            f"No thumbnail found for {filename} (neither custom nor auto-generated)"
        )
        return None

    except Exception as e:
        contribution_logger.error(
            f"Error getting thumbnail from Google Drive with fallback: {e}"
        )
        return None


def _download_gdrive_thumbnail(gdrive_service, file_id: str) -> Optional[bytes]:
    """
    Download thumbnail from Google Drive using the thumbnail API.

    Args:
        gdrive_service: Google Drive service instance
        file_id: Google Drive file ID

    Returns:
        Thumbnail image data as bytes, or None if not found
    """
    try:
        # Use Google Drive's thumbnail API
        import requests

        thumbnail_url = f"https://drive.google.com/thumbnail?id={file_id}&sz=w800-h600"

        # Get access token from the service
        credentials = gdrive_service._http.credentials

        # Check if credentials need refresh
        if not credentials.valid:
            # Create a request object for refreshing credentials
            from google.auth.transport.requests import Request

            request = Request()
            credentials.refresh(request)

        access_token = credentials.token

        # Download thumbnail with authorization
        headers = {"Authorization": f"Bearer {access_token}"}
        response = requests.get(thumbnail_url, headers=headers)

        if response.status_code == 200:
            return response.content
        else:
            contribution_logger.warning(
                f"Failed to download thumbnail for {file_id}: {response.status_code}"
            )
            return None

    except Exception as e:
        contribution_logger.error(f"Error downloading thumbnail for {file_id}: {e}")
        return None


def _upload_thumbnail_to_r2(
    contribution_uid: str, filename: str, thumbnail_data: bytes
):
    """
    Upload thumbnail to R2 for permanent storage.

    Args:
        contribution_uid: The contribution identifier
        filename: The filename
        thumbnail_data: Thumbnail image data as bytes
    """
    try:
        from app.utils.cloudflare.r2 import upload_banner

        # Create R2 key for the thumbnail
        safe_filename = filename.replace(" ", "_").replace("/", "_")
        r2_key = f"thumbnails/{contribution_uid}/{safe_filename}.jpg"

        # Convert bytes to BytesIO stream
        thumbnail_stream = io.BytesIO(thumbnail_data)

        # Upload to R2
        upload_banner(thumbnail_stream, r2_key)

        contribution_logger.info(f"Uploaded thumbnail to R2: {r2_key}")

    except Exception as e:
        contribution_logger.error(f"Error uploading thumbnail to R2: {e}")
        # Don't raise exception as this is not critical


def invalidate_thumbnail_cache(contribution_uid: str, filename: str = None):
    """
    Invalidate thumbnail cache for a specific file or all files in a contribution.

    Args:
        contribution_uid: The contribution identifier
        filename: Optional specific filename. If None, invalidates all thumbnails for the contribution

    Returns:
        Number of cache keys invalidated
    """
    try:
        if filename:
            # Invalidate specific file thumbnail
            cache_key = f"thumbnail:{contribution_uid}:{filename}"
            result = redis_instance.delete(cache_key)
            if result:
                contribution_logger.info(
                    f"Invalidated thumbnail cache for {contribution_uid}/{filename}"
                )
            return result
        else:
            # Invalidate all thumbnails for the contribution
            pattern = f"thumbnail:{contribution_uid}:*"
            keys = redis_instance.keys(pattern)
            if keys:
                result = redis_instance.delete(*keys)
                contribution_logger.info(
                    f"Invalidated {result} thumbnail cache entries for contribution {contribution_uid}"
                )
                return result
            return 0

    except Exception as e:
        contribution_logger.error(f"Error invalidating thumbnail cache: {e}")
        return 0


def get_contribution_file_thumbnail_with_freshness_check(
    contribution_uid: str, filename: str, force_refresh: bool = False
) -> StreamingResponse:
    """
    Get thumbnail for a specific file with optional freshness check against Google Drive.

    Args:
        contribution_uid: The contribution identifier
        filename: The filename to get thumbnail for
        force_refresh: If True, bypasses cache and fetches fresh thumbnail

    Returns:
        StreamingResponse with the thumbnail image

    Raises:
        DataNotFoundError: If contribution or file not found
        Exception: For other processing errors
    """
    cache_key = f"thumbnail:{contribution_uid}:{filename}"

    try:
        # If force_refresh is True, skip cache check
        if not force_refresh:
            # Check cache first
            cached_thumbnail = redis_instance.get(cache_key)
            if cached_thumbnail:
                contribution_logger.info(
                    f"Serving thumbnail from cache for {contribution_uid}/{filename}"
                )
                return StreamingResponse(
                    io.BytesIO(cached_thumbnail),
                    media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=3600"},
                )

        # Get thumbnail from Google Drive (fresh fetch)
        thumbnail_data = _get_thumbnail_from_gdrive(contribution_uid, filename)

        if thumbnail_data:
            # Cache the thumbnail for 2 minutes
            redis_instance.setex(cache_key, 120, thumbnail_data)

            # Also upload to R2 for permanent storage
            _upload_thumbnail_to_r2(contribution_uid, filename, thumbnail_data)

            cache_status = "force refreshed" if force_refresh else "fresh"
            contribution_logger.info(
                f"Serving {cache_status} thumbnail for {contribution_uid}/{filename}"
            )
            return StreamingResponse(
                io.BytesIO(thumbnail_data),
                media_type="image/jpeg",
                headers={"Cache-Control": "public, max-age=3600"},
            )
        else:
            raise general_errors.DataNotFoundError

    except Exception as e:
        contribution_logger.error(
            f"Error getting thumbnail for {contribution_uid}/{filename}: {e}"
        )
        raise


def get_contribution_file_thumbnail_with_fallback(
    contribution_uid: str, filename: str, force_refresh: bool = False
) -> StreamingResponse:
    """
    Get thumbnail for a specific file with fallback logic for when custom thumbnail doesn't exist.

    This function implements the specific logic requested:
    1. First tries to get custom thumbnail ({filename}_thumbnail.png)
    2. If no custom thumbnail exists, gets auto-generated thumbnail from Google Drive
    3. Uses caching for improved performance

    Args:
        contribution_uid: The contribution identifier
        filename: The base filename (without _thumbnail.png suffix)
        force_refresh: If True, bypasses cache and fetches fresh thumbnail

    Returns:
        StreamingResponse with the thumbnail image

    Raises:
        DataNotFoundError: If contribution or file not found
        HTTPException: For HTTP-specific errors
        Exception: For other processing errors
    """
    # Create cache key for the base filename
    cache_key = f"thumbnail:{contribution_uid}:{filename}"

    try:
        # If force_refresh is True, skip cache check
        if not force_refresh:
            # Check cache first
            cached_thumbnail = redis_instance.get(cache_key)
            if cached_thumbnail:
                contribution_logger.info(
                    f"Serving thumbnail from cache for {contribution_uid}/{filename}"
                )
                return StreamingResponse(
                    io.BytesIO(cached_thumbnail),
                    media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=3600"},
                )

        # Get thumbnail from Google Drive with fallback logic
        thumbnail_data = _get_thumbnail_from_gdrive_with_fallback(
            contribution_uid, filename
        )

        if thumbnail_data:
            # Cache the thumbnail for 2 minutes
            redis_instance.setex(cache_key, 120, thumbnail_data)

            # Also upload to R2 for permanent storage
            _upload_thumbnail_to_r2(contribution_uid, filename, thumbnail_data)

            cache_status = "force refreshed" if force_refresh else "fresh"
            contribution_logger.info(
                f"Serving {cache_status} thumbnail for {contribution_uid}/{filename}"
            )
            return StreamingResponse(
                io.BytesIO(thumbnail_data),
                media_type="image/jpeg",
                headers={"Cache-Control": "public, max-age=3600"},
            )
        else:
            from fastapi import HTTPException

            raise HTTPException(status_code=404, detail="Thumbnail not found")

    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        contribution_logger.error(
            f"Error getting thumbnail for {contribution_uid}/{filename}: {e}"
        )
        raise


def _find_thumbnail_file(filename: str, drive_files: List[Dict]) -> Optional[str]:
    """
    Find a thumbnail file for a given video filename.

    Args:
        filename: The base filename of the video
        drive_files: List of Google Drive files

    Returns:
        Google Drive file ID of the thumbnail file, or None if not found
    """
    # Get base filename without extension
    base_name = os.path.splitext(filename)[0]
    thumbnail_filename = f"{base_name}_thumbnail"

    # Common image file extensions
    image_extensions = [
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".bmp",
        ".webp",
        ".tiff",
        ".svg",
    ]

    contribution_logger.debug(
        f"Looking for thumbnail: '{thumbnail_filename}' for video: '{filename}'"
    )
    contribution_logger.debug(f"Video base name: '{base_name}'")
    contribution_logger.debug(
        f"Raw filename received: '{filename}', splitext result: '{base_name}'"
    )

    for drive_file in drive_files:
        file_name = drive_file.get("name", "")
        file_base = os.path.splitext(file_name)[0]
        file_ext = os.path.splitext(file_name)[1].lower()

        # Skip non-image files
        if file_ext not in image_extensions:
            continue

        contribution_logger.debug(
            f"Checking image file: '{file_name}' -> base: '{file_base}'"
        )

        # Check if this is a thumbnail file for our video
        # Exact matching only: check if the file base ends with "_thumbnail"
        # and the part before "_thumbnail" exactly matches our video base name
        if file_base.endswith("_thumbnail"):
            # Extract the video name part (everything before "_thumbnail")
            video_part = file_base[: -len("_thumbnail")]
            contribution_logger.debug(
                f"Found thumbnail candidate: video_part='{video_part}', looking_for='{base_name}'"
            )

            # Only use exact match to prevent false positives
            # Example: test.mp4 should NOT match test1.mp4_thumbnail.webp
            if video_part == base_name:
                contribution_logger.info(
                    f"Found thumbnail file (exact match): '{file_name}' for video: '{filename}'"
                )
                return drive_file.get("id")

    contribution_logger.warning(
        f"No thumbnail file found for video: '{filename}' (looking for: '{thumbnail_filename}.*')"
    )
    return None


def _is_video_file(file_dict: Dict) -> bool:
    """
    Check if a Google Drive file is a video file based on mimeType and file extension.

    Args:
        file_dict: Google Drive file dictionary containing 'name' and 'mimeType'

    Returns:
        True if the file is a video file, False otherwise
    """
    # Check by mimeType first (more reliable)
    mime_type = file_dict.get("mimeType", "").lower()
    if mime_type.startswith("video/"):
        return True

    # Fallback: check by file extension
    file_name = file_dict.get("name", "")
    if file_name:
        file_ext = os.path.splitext(file_name)[1].lower()
        video_extensions = [
            ".mp4",
            ".avi",
            ".mov",
            ".wmv",
            ".flv",
            ".webm",
            ".mkv",
            ".m4v",
            ".3gp",
            ".mpg",
            ".mpeg",
            ".m2v",
            ".mxf",
            ".ogv",
        ]
        return file_ext in video_extensions

    return False


def _find_file_in_gdrive(gdrive_service, folder_id: str, filename_base: str):
    """
    Finds a file in a Google Drive folder with a given base name, ignoring extension.
    """
    try:
        files = (
            gdrive_service.files()
            .list(
                q=f"'{folder_id}' in parents and trashed = false and (name contains '{filename_base}')",
                fields="files(id, name)",
                supportsAllDrives=True,
            )
            .execute()
            .get("files", [])
        )

        for f in files:
            if os.path.splitext(f["name"])[0] == filename_base:
                return f
        return None
    except HttpError as e:
        contribution_logger.error(
            f"Error searching for file {filename_base} in GDrive: {e}"
        )
        return None


def _download_gdrive_file_to_memory(
    gdrive_service, file_id: str
) -> Optional[io.BytesIO]:
    """
    Downloads a Google Drive file into a BytesIO memory buffer.
    """
    try:
        request = gdrive_service.files().get_media(
            fileId=file_id, supportsAllDrives=True
        )
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        fh.seek(0)
        return fh
    except HttpError as e:
        contribution_logger.error(f"Error downloading file {file_id} from GDrive: {e}")
        return None


def get_banner(
    contribution_uid: str, banner_type: Literal["channel", "course"]
) -> io.BytesIO:
    """
    Gets a banner for a contribution, from GDrive if it exists, otherwise generates it.
    """
    gdrive_service = get_gdrive_service()

    # 1. Get contribution data
    try:
        contribution_response = (
            course_contribution_db.select(
                "google_drive_folder_id, course_name, course_tutor, course_id, group_id, course_description"
            )
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
        if not contribution_response.data:
            raise general_errors.DataNotFoundError("Contribution not found.")
    except Exception as e:
        contribution_logger.error(
            f"Failed to retrieve contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    contribution_data = contribution_response.data[0]
    folder_id = contribution_data.get("google_drive_folder_id")

    # 2. Try to find pre-uploaded banner in Google Drive
    if folder_id:
        banner_filename_base = f"{banner_type}_banner"
        banner_file = _find_file_in_gdrive(
            gdrive_service, folder_id, banner_filename_base
        )

        if banner_file:
            contribution_logger.info(
                f"Found pre-uploaded {banner_type} banner in GDrive for {contribution_uid}."
            )
            image_stream = _download_gdrive_file_to_memory(
                gdrive_service, banner_file["id"]
            )
            if image_stream:
                return image_stream

    # 3. If not found, generate the banner using og_banner
    contribution_logger.info(f"Generating {banner_type} banner for {contribution_uid}.")

    group_id = contribution_data.get("group_id")
    group_name = None
    if group_id:
        try:
            group_response = (
                groups_db.select("name").eq("id", group_id).limit(1).execute()
            )
            if group_response.data:
                group_name = group_response.data[0].get("name")
        except Exception as e:
            contribution_logger.error(
                f"Failed to retrieve group name for group {group_id}: {e}"
            )

    course_name = contribution_data.get("course_name", "未命名課程")
    title = course_name

    if banner_type == "course":
        # For course banners, collect tutor information
        tutors = []
        course_id = contribution_data.get("course_id")
        if course_id:
            tutor_data = get_course_tutors_by_course_id(course_id)
            if tutor_data:
                tutors = [
                    tutor.get("name", "") for tutor in tutor_data if tutor.get("name")
                ]
        else:
            tutor_data = contribution_data.get("course_tutor", [])
            if tutor_data:
                tutors = [
                    tutor.get("name", "") for tutor in tutor_data if tutor.get("name")
                ]

        # Use the dedicated course banner generator
        return generate_course_og_banner(
            title, tutors, contribution_data.get("course_description")
        )
    else:
        # For channel banners, use the generic banner generator
        title = group_name
        return create_og_banner(title)


def get_gdrive_submission_preview(
    contribution_uid: str, force_update_thumbnail: bool = False
):
    """
    Generates a submission preview from files in a Google Drive folder.

    Args:
        contribution_uid: The contribution identifier
        force_update_thumbnail: If True, forces refresh of thumbnails from Google Drive
    """
    # If force_update_thumbnail is True, invalidate all thumbnail cache for this contribution
    if force_update_thumbnail:
        invalidate_thumbnail_cache(contribution_uid)
        contribution_logger.info(
            f"Force refreshed thumbnails for contribution {contribution_uid}"
        )
    gdrive_service = get_gdrive_service()

    # Get folder id from contribution data
    try:
        contribution_response = (
            course_contribution_db.select(
                "google_drive_folder_id, course_name, course_tutor"
            )
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
        if not contribution_response.data:
            raise general_errors.DataNotFoundError
    except Exception as e:
        contribution_logger.error(
            f"Failed to retrieve contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    contribution_data = contribution_response.data[0]
    google_drive_folder_id = contribution_data.get("google_drive_folder_id")
    course_name = contribution_data.get("course_name")

    if not google_drive_folder_id:
        raise InvalidPayloadError

    try:
        drive_files_list = (
            gdrive_service.files()
            .list(
                q=f"'{google_drive_folder_id}' in parents and trashed = false",
                fields="files(id, name, mimeType, thumbnailLink, videoMediaMetadata)",
                supportsAllDrives=True,
                includeItemsFromAllDrives=True,
            )
            .execute()
            .get("files", [])
        )
    except HttpError as e:
        raise QueryError

    sheet_file_name = "課程檔案資訊"
    sheet_file_info = None
    other_drive_files = []

    # channel_banner_file = None
    course_banner_file = None

    contribution_logger.debug(
        f"Processing {len(drive_files_list)} files in Google Drive folder {google_drive_folder_id}."
    )

    contribution_logger.debug(drive_files_list)

    for f in drive_files_list:
        if (
            f["name"] == sheet_file_name
            and f["mimeType"] == "application/vnd.google-apps.spreadsheet"
        ):
            sheet_file_info = f
        elif f["name"] != "需要幫忙嗎？請點我！":
            filename_base = os.path.splitext(f["name"])[0]
            if filename_base == "course_banner":
                course_banner_file = f
            elif _is_video_file(f):
                # Only add video files to other_drive_files for processing
                other_drive_files.append(f)
            # Ignore non-video files (except banners and spreadsheet)

    if not sheet_file_info:
        raise DataNotFoundError

    try:
        request = gdrive_service.files().export_media(
            fileId=sheet_file_info["id"],
            mimeType="text/csv",
        )
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        fh.seek(0)
        sheet_content = fh.read().decode("utf-8")
        csv_reader = csv.DictReader(io.StringIO(sheet_content))
        sheet_data = [
            row for row in csv_reader if any(val.strip() for val in row.values())
        ]
    except HttpError as e:
        raise QueryError
    except Exception as e:
        raise QueryError

    drive_file_map = {f["name"]: f for f in other_drive_files}
    sheet_file_map = {
        row.get("檔案名稱"): row for row in sheet_data if row.get("檔案名稱")
    }

    drive_filenames = set(drive_file_map.keys())
    sheet_filenames = set(sheet_file_map.keys())

    valid_filenames = drive_filenames.intersection(sheet_filenames)
    files_not_in_drive = sheet_filenames - drive_filenames
    files_not_in_sheet = drive_filenames - sheet_filenames

    valid_video_list = []
    for filename in sorted(list(valid_filenames)):
        sheet_row = sheet_file_map[filename]
        drive_file = drive_file_map[filename]

        try:
            order = int(sheet_row.get("順序"))
        except (ValueError, TypeError):
            order = None

        # Extract duration from video metadata if available
        duration_second = None
        video_metadata = drive_file.get("videoMediaMetadata")
        if video_metadata and "durationMillis" in video_metadata:
            try:
                duration_millis = int(video_metadata["durationMillis"])
                duration_second = duration_millis // 1000  # Convert to seconds
            except (ValueError, TypeError):
                duration_second = None

        # Return local thumbnail URL with backend host FQDN instead of Google Drive URL
        backend_url = config.BACKEND_URL or ""
        if backend_url:
            local_thumbnail_url = f"{backend_url}/contribution/{contribution_uid}/content/thumbnail?filename={filename}"
        else:
            local_thumbnail_url = f"/contribution/{contribution_uid}/content/thumbnail?filename={filename}"

        valid_video_list.append(
            {
                "video_order": order,
                "file_id": drive_file.get("id"),
                "file_name": filename,
                "video_title": sheet_row.get("影片標題"),
                "summary": sheet_row.get("影片副標題（可選）"),
                "video_description": sheet_row.get("影片簡介"),
                "video_thumbnail": local_thumbnail_url,
                "duration_second": duration_second,
            }
        )

    valid_video_list.sort(
        key=lambda x: x["video_order"] if x["video_order"] is not None else float("inf")
    )

    invalid_file_not_exist = []
    for filename in sorted(list(files_not_in_drive)):
        sheet_row = sheet_file_map[filename]
        invalid_file_not_exist.append(
            {
                "file_name": filename,
                "video_title": sheet_row.get("影片標題"),
                "video_description": sheet_row.get("影片簡介"),
            }
        )

    invalid_metadata_not_exist = []
    for filename in sorted(list(files_not_in_sheet)):
        drive_file = drive_file_map[filename]
        file_id = drive_file.get("id")
        public_thumbnail_url = _get_public_thumbnail_url(file_id)

        invalid_metadata_not_exist.append(
            {
                "file_id": file_id,
                "file_name": filename,
                "file_thumbnail": public_thumbnail_url,
            }
        )

    if course_banner_file is None:
        try:
            contribution_logger.info(
                f"Generating OG course banner for contribution {contribution_uid}"
            )
            # Get tutor information from contribution data if available
            tutors = []
            course_tutor_data = contribution_data.get("course_tutor", [])
            if course_tutor_data:
                tutors = [
                    tutor.get("name", "")
                    for tutor in course_tutor_data
                    if tutor.get("name")
                ]

            # Prepare course data for OG banner generation

            course_data = {
                "title": course_name or "未命名課程",
                "subtitle": ", ".join(tutors) if tutors else "",
                "description": contribution_data.get("course_description", ""),
            }

            # Generate OG URL using the frontend URL
            og_url = generate_og_url(course_data, config.FRONTEND_URL)
            contribution_logger.info(f"Generated OG URL: {og_url}")

            # Download the OG image from the frontend
            try:
                response = requests.get(og_url, timeout=30)
                response.raise_for_status()

                # Create a temporary file to store the downloaded image
                with tempfile.NamedTemporaryFile(
                    delete=False, suffix=".png"
                ) as temp_file:
                    temp_file.write(response.content)
                    temp_file_path = temp_file.name

                # Upload the downloaded image to R2
                from app.utils.cloudflare.r2 import upload_banner

                with open(temp_file_path, "rb") as f:
                    banner_stream = io.BytesIO(f.read())

                # Clean up temporary file
                os.unlink(temp_file_path)

                # Convert banner stream to base64 for display
                banner_stream.seek(0)
                banner_bytes = banner_stream.read()
                banner_base64 = base64.b64encode(banner_bytes).decode("utf-8")

                # Create a virtual banner file reference with base64 data
                course_banner_file = {
                    "id": f"generated_og_course_banner_{contribution_uid}",
                    "name": "course_banner_generated_og.png",
                    "generated": True,
                    "og_generated": True,
                    "og_url": og_url,
                    "thumbnailLink": f"data:image/png;base64,{banner_base64}",
                    "banner_stream": io.BytesIO(banner_bytes),
                }
                contribution_logger.info(
                    f"Successfully generated OG course banner for {contribution_uid}"
                )

            except Exception as og_error:
                contribution_logger.error(
                    f"Failed to download OG banner, falling back to local generation: {og_error}"
                )

                # Fallback to local banner generation
                title = course_name or "未命名課程"
                banner_stream = generate_course_og_banner(
                    title, tutors, contribution_data.get("course_description")
                )

                # Convert banner stream to base64
                banner_stream.seek(0)
                banner_bytes = banner_stream.read()
                banner_base64 = base64.b64encode(banner_bytes).decode("utf-8")

                # Create a virtual banner file reference with base64 data
                course_banner_file = {
                    "id": f"generated_course_banner_{contribution_uid}",
                    "name": "course_banner_generated.png",
                    "generated": True,
                    "thumbnailLink": f"data:image/png;base64,{banner_base64}",
                    "banner_stream": io.BytesIO(banner_bytes),
                }
                contribution_logger.info(
                    f"Successfully generated fallback course banner for {contribution_uid}"
                )

        except Exception as e:
            contribution_logger.error(
                f"Failed to generate course banner for {contribution_uid}: {e}"
            )
    else:
        # Update thumbnailLink for existing banner files
        if course_banner_file and course_banner_file.get("id"):
            course_banner_file["thumbnailLink"] = (
                f"https://drive.google.com/thumbnail?id={course_banner_file['id']}&sz=w800-h600"
            )

    return {
        "course_banner_file": course_banner_file,
        "valid_video_count": len(valid_video_list),
        "valid_video_list": valid_video_list,
        "invalid_video_count": len(invalid_file_not_exist)
        + len(invalid_metadata_not_exist),
        "invalid_video_list": {
            "file_not_exist": invalid_file_not_exist,
            "metadata_not_exist": invalid_metadata_not_exist,
        },
    }


def create_group(
    group_creation_payload: Group_Creation_Data,
    contributor_uid: str,
) -> Group_data:
    """

    Create a group.

    Note:

    JWT Required, Require permission:

        CREATE_GROUP

    Args:

        group_creation_payload (Group_Creation_Data): Group creation data.

        token_payload (Token_Data): Token payload.

    Returns:

    Raises:

        PermissionDeniedError: If the user does not have permission to create a group.

        GroupCreateError: If the group creation fails


    """

    global_admin_uid = config.GLOBAL_ADMIN_UID
    # Create a group
    try:
        group = groups_db.insert(
            {
                "name": group_creation_payload.name,
                "description": group_creation_payload.description,
                "owner": global_admin_uid,
                "banner_uri": group_creation_payload.banner_uri,
                "icon_uri": group_creation_payload.icon_uri,
                "view_scope": group_creation_payload.view_scope.value,
            }
        ).execute()
    except Exception as e:
        contribution_logger.error(e)
        raise general_errors.GroupCreateError

    try:
        # Add the user to the group as an admin
        user_roles_db.insert(
            [
                {
                    "uid": global_admin_uid,
                    "group_id": group.data[0].get("id"),
                    "role_id": 4,
                },
                {
                    "uid": contributor_uid,
                    "group_id": group.data[0].get("id"),
                    "role_id": 6,
                },
                {
                    "uid": contributor_uid,
                    "group_id": group.data[0].get("id"),
                    "role_id": 7,
                },
            ]
        ).execute()

    except Exception as e:
        contribution_logger.error(e)
        raise general_errors.GroupCreateError

    group_id = group.data[0].get("id")

    if group_creation_payload.tags != None:
        update_group_tags(group_id, group_creation_payload.tags)

    try:
        response = groups_db.select("*").eq("id", group_id).execute().data[0]

        # get group tags
        _tags = get_group_tags_by_group_id(group_id)
        response["tags"] = _tags

    except Exception as e:
        contribution_logger.error(
            f"Failed to get group data for group {group_id}: {str(e)}"
        )
        raise general_errors.DatabaseError

    return response


async def download_youtube_video(video_id: str, output_path: str) -> bool:
    """
    Download a single YouTube video and save it to *output_path*.

    This implementation uses the `yt_dlp` **Python API** instead of invoking the
    command-line executable via *subprocess* which avoids shell availability
    issues and makes it easier to handle errors and retries.

    The function is *async*-friendly by executing the blocking download logic in
    a background thread via `loop.run_in_executor(...)`.

    Args:
        video_id: 11-character YouTube video id.
        output_path: Absolute path (including final file name) where the
                     resulting video (MP4) should be stored. The parent
                     directory **must already exist**.

    Returns:
        True  — download succeeded and the resulting file size > 0 bytes.
        False — any error occurred (already logged) or file is empty.
    """

    def progress_hook(d):
        if d["status"] == "finished":
            contribution_logger.info(f"yt-dlp hook: Download finished for {video_id}")
        elif d["status"] == "error":
            contribution_logger.error(
                f"yt-dlp hook: Error during download for {video_id}"
            )

    ydl_opts = {
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "outtmpl": output_path,
        "retries": 3,
        "progress_hooks": [progress_hook],
        "verbose": True,
    }

    # The yt_dlp Python API is blocking, so run it in a thread pool to avoid
    # blocking the event-loop.
    loop = asyncio.get_running_loop()

    def _download() -> bool:
        try:
            # Ensure the target file doesn't exist from a previous failed run
            if os.path.exists(output_path):
                contribution_logger.warning(
                    f"Removing pre-existing file at {output_path}"
                )
                os.remove(output_path)

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                status = ydl.download([f"https://www.youtube.com/watch?v={video_id}"])
                if status != 0:
                    contribution_logger.error(
                        f"yt-dlp download of {video_id} failed with status code: {status}"
                    )
                    return False
            return True
        except yt_dlp.utils.DownloadError as e:
            contribution_logger.error(f"yt-dlp DownloadError for {video_id}: {e}")
            return False
        except Exception as e:
            contribution_logger.error(
                f"yt_dlp raised an exception while downloading {video_id}: {e}"
            )
            return False

    success = await loop.run_in_executor(None, _download)

    if not success:
        return False

    # Confirm file exists and is not empty
    try:
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            return True
        contribution_logger.warning(
            f"Download reported success but resulting file is missing or empty: {output_path}"
        )
        return False
    except Exception as e:
        contribution_logger.error(f"Unable to stat downloaded file {output_path}: {e}")
        return False


async def download_google_drive_file(file_id: str, output_path: str) -> bool:
    """
    Download file from Google Drive
    """
    try:
        from app.utils.gdrive import get_gdrive_service

        gdrive_service = get_gdrive_service()
        if not gdrive_service:
            contribution_logger.error("Failed to get Google Drive service")
            return False

        # Get file
        request = gdrive_service.files().get_media(
            fileId=file_id, supportsAllDrives=True
        )

        with open(output_path, "wb") as f:
            downloader = MediaIoBaseDownload(f, request)
            done = False
            while not done:
                status, done = downloader.next_chunk()
                contribution_logger.info(
                    f"Download progress: {int(status.progress() * 100)}%"
                )

        contribution_logger.info(f"Successfully downloaded Google Drive file {file_id}")
        return True

    except Exception as e:
        contribution_logger.error(f"Error downloading Google Drive file: {e}")
        return False


async def upload_to_cloudflare_stream(
    file_path: str, upload_url: str, file_size: int
) -> bool:
    """
    Upload file to Cloudflare Stream using TUS protocol
    """
    try:
        from tuspy.client import TusClient

        # Create TUS client
        client = TusClient(upload_url)

        # Upload file
        with open(file_path, "rb") as file_stream:
            # Set chunk size to 5MB
            client.set_chunk_size(5 * 1024 * 1024)

            # Upload file
            client.upload(file_stream)

        contribution_logger.info("Successfully uploaded file to Cloudflare Stream")
        return True

    except Exception as e:
        contribution_logger.error(
            f"Error uploading to Cloudflare Stream with tuspy: {e}"
        )
        # If tuspy fails, fallback to custom implementation
        try:
            return await upload_to_cloudflare_stream_fallback(
                file_path, upload_url, file_size
            )
        except Exception as fallback_error:
            contribution_logger.error(f"Fallback upload also failed: {fallback_error}")
            return False


async def upload_to_cloudflare_stream_fallback(
    file_path: str, upload_url: str, file_size: int
) -> bool:
    """
    Fallback implementation for TUS upload
    """
    try:
        # TUS upload implementation
        chunk_size = 5 * 1024 * 1024  # 5MB chunks

        async with aiohttp.ClientSession() as session:
            # First send PATCH request to start upload
            headers = {
                "Tus-Resumable": "1.0.0",
                "Upload-Offset": "0",
                "Content-Type": "application/offset+octet-stream",
            }

            async with aiofiles.open(file_path, "rb") as f:
                offset = 0

                while offset < file_size:
                    # Read chunk
                    chunk = await f.read(chunk_size)
                    if not chunk:
                        break

                    # Update headers
                    headers["Upload-Offset"] = str(offset)

                    # Send PATCH request
                    async with session.patch(
                        upload_url, data=chunk, headers=headers
                    ) as response:
                        if response.status not in [200, 204]:
                            contribution_logger.error(
                                f"Upload failed at offset {offset}: {response.status}"
                            )
                            return False

                        # Update offset
                        offset += len(chunk)
                        progress = (offset / file_size) * 100
                        contribution_logger.info(f"Upload progress: {progress:.1f}%")

        contribution_logger.info(
            "Successfully uploaded file to Cloudflare Stream using fallback method"
        )
        return True

    except Exception as e:
        contribution_logger.error(
            f"Error uploading to Cloudflare Stream (fallback): {e}"
        )
        return False


def get_gdrive_file_metadata_from_submission(
    contribution_uid: str, file_id: str
) -> dict:
    """
    Get metadata for a specific Google Drive file using the submission preview system
    """
    try:
        # Get the submission preview data which contains all file metadata
        submission_data = get_gdrive_submission_preview(contribution_uid)

        # First, get the file name from Google Drive API
        gdrive_service = get_gdrive_service()
        if not gdrive_service:
            contribution_logger.error("Failed to get Google Drive service")
            return {}

        try:
            file_info = (
                gdrive_service.files()
                .get(fileId=file_id, fields="name", supportsAllDrives=True)
                .execute()
            )
            file_name = file_info.get("name", "")
        except Exception as e:
            contribution_logger.error(f"Error getting file name from Google Drive: {e}")
            return {}

        # Look for the file in the valid video list
        valid_videos = submission_data.get("valid_video_list", [])
        for video in valid_videos:
            if video.get("file_name") == file_name:
                return {
                    "title": video.get("video_title", file_name),
                    "subtitle": video.get("summary", ""),
                    "description": video.get("video_description", ""),
                    "order": video.get("video_order"),
                    "thumbnail": video.get("video_thumbnail"),
                    "duration_second": video.get("duration_second"),
                }

        # If not found in valid videos, check invalid lists
        invalid_lists = submission_data.get("invalid_video_list", {})
        for invalid_type, invalid_videos in invalid_lists.items():
            for video in invalid_videos:
                if video.get("file_name") == file_name:
                    return {
                        "title": video.get("video_title", file_name),
                        "subtitle": video.get("summary", ""),
                        "description": video.get("video_description", ""),
                        "order": None,
                        "thumbnail": video.get("file_thumbnail"),
                        "duration_second": None,
                    }

        # If not found anywhere, return basic info
        contribution_logger.warning(
            f"File {file_name} not found in submission metadata"
        )
        return {
            "title": file_name,
            "subtitle": "",
            "description": "",
            "order": None,
            "thumbnail": None,
            "duration_second": None,
        }

    except Exception as e:
        contribution_logger.error(f"Error getting Google Drive file metadata: {e}")
        return {
            "title": f"Drive File {file_id}",
            "subtitle": "",
            "description": "",
            "order": None,
            "thumbnail": None,
            "duration_second": None,
        }


def process_contribution_tutors(course_tutors_data: List[Dict]) -> List[int]:
    """
    Process tutor data from contribution and create/find tutors, returning tutor IDs.

    Args:
        course_tutors_data: List of tutor dicts with 'name' and 'description' keys

    Returns:
        List of tutor IDs that can be used with update_tutors function

    Raises:
        HTTPException: If database operations fail
    """
    if not course_tutors_data:
        return []

    tutor_ids = []

    for tutor_data in course_tutors_data:
        tutor_name = tutor_data.get("name", "").strip()
        tutor_description = tutor_data.get("description", "").strip()

        if not tutor_name:
            contribution_logger.warning(f"Skipping tutor with empty name: {tutor_data}")
            continue

        try:
            # Check if tutor already exists by name
            existing_tutor = (
                tutor_info_db.select("id").eq("name", tutor_name).limit(1).execute()
            )

            if existing_tutor.data:
                # Tutor already exists, use existing ID
                tutor_id = existing_tutor.data[0]["id"]
                contribution_logger.info(
                    f"Found existing tutor: {tutor_name} (ID: {tutor_id})"
                )
            else:
                # Create new tutor
                new_tutor_data = {
                    "name": tutor_name,
                    "description": tutor_description,
                    "title": tutor_description,  # Use description as title if no title provided
                }

                created_tutor = tutor_info_db.insert(new_tutor_data).execute()

                if not created_tutor.data:
                    raise Exception(f"Failed to create tutor: {tutor_name}")

                tutor_id = created_tutor.data[0]["id"]
                contribution_logger.info(
                    f"Created new tutor: {tutor_name} (ID: {tutor_id})"
                )

            tutor_ids.append(tutor_id)

        except Exception as e:
            contribution_logger.error(f"Error processing tutor {tutor_name}: {e}")
            # Continue processing other tutors even if one fails
            continue

    return tutor_ids


def create_upload_task(contribution_uid: str, payload: File_Upload_Data):
    """Helper function to create a Cloud Task for file upload."""
    if not all(
        [
            config.GCP_PROJECT,
            config.GCP_QUEUE,
            config.GCP_LOCATION,
            config.DOWNLOAD_UPLOAD_ENDPOINT,
            config.PASSCODE,
            config.GOOGLE_SERVICE_ACCOUNT_CREDENTIALS,
            config.GCP_SERVICE_ACCOUNT_EMAIL,
        ]
    ):
        contribution_logger.error("GCP configuration is missing.")
        contribution_logger.warning(
            "Skipping task creation due to missing GCP configuration."
        )
        return

    try:
        creds_info = json.loads(config.GOOGLE_SERVICE_ACCOUNT_CREDENTIALS)
        credentials = service_account.Credentials.from_service_account_info(creds_info)
        client = tasks_v2.CloudTasksClient(credentials=credentials)
    except Exception as e:
        contribution_logger.error(f"Failed to logging GCP configuration: {e}")
        contribution_logger.warning(
            "Skipping task creation due to missing GCP configuration."
        )
        return

    try:
        parent = client.queue_path(
            config.GCP_PROJECT, config.GCP_LOCATION, config.GCP_QUEUE
        )

        task_payload = payload.model_dump_json()

        task = {
            "http_request": {
                "http_method": tasks_v2.HttpMethod.POST,
                "url": f"{config.DOWNLOAD_UPLOAD_ENDPOINT}/contribution/{contribution_uid}/upload_file",
                "headers": {"Content-type": "application/json"},
                "body": task_payload.encode(),
                "oidc_token": {
                    "service_account_email": config.GCP_SERVICE_ACCOUNT_EMAIL,
                },
            }
        }

        client.create_task(parent=parent, task=task)
        contribution_logger.info(
            f"Created Cloud Task for contribution {contribution_uid} with payload: {task_payload}"
        )

    except Exception as e:
        contribution_logger.error(
            f"Failed to create Cloud Task for contribution {contribution_uid}: {e}"
        )


def disable_google_drive_folder_edit_permission(contribution_uid: str):
    """
    Disable the edit permission for the google drive folder
    """
    try:
        gdrive_service = get_gdrive_service()
        if not gdrive_service:
            contribution_logger.error("Failed to get Google Drive service")
            return

        # Get the contribution data
        contribution_response = (
            course_contribution_db.select("google_drive_folder_id")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
        if not contribution_response.data:
            contribution_logger.error(f"Contribution {contribution_uid} not found")
            return

        folder_id = contribution_response.data[0].get("google_drive_folder_id")
        if not folder_id:
            contribution_logger.error(
                f"Contribution {contribution_uid} has no Google Drive folder"
            )
            return

        # Get current permissions for the folder
        try:
            permissions_list = (
                gdrive_service.permissions()
                .list(fileId=folder_id, supportsAllDrives=True)
                .execute()
            )

            # Find the "anyone" permission and update it to reader
            anyone_permission_id = None
            for permission in permissions_list.get("permissions", []):
                if permission.get("type") == "anyone":
                    anyone_permission_id = permission.get("id")
                    break

            if anyone_permission_id:
                # Update the existing "anyone" permission to reader
                updated_permission = {"role": "reader"}
                gdrive_service.permissions().update(
                    fileId=folder_id,
                    permissionId=anyone_permission_id,
                    body=updated_permission,
                    supportsAllDrives=True,
                ).execute()
                contribution_logger.info(
                    f"Updated existing 'anyone' permission to reader for {contribution_uid}"
                )
            else:
                # If no "anyone" permission exists, create a new reader permission
                new_permission = {"type": "anyone", "role": "reader"}
                gdrive_service.permissions().create(
                    fileId=folder_id, body=new_permission, supportsAllDrives=True
                ).execute()
                contribution_logger.info(
                    f"Created new 'anyone' reader permission for {contribution_uid}"
                )

        except Exception as e:
            contribution_logger.error(
                f"Error disabling Google Drive folder edit permission: {e}"
            )
            return

        contribution_logger.info(
            f"Disabled Google Drive folder edit permission for {contribution_uid}"
        )
    except Exception as e:
        contribution_logger.error(
            f"Error disabling Google Drive folder edit permission: {e}"
        )
        return


def check_contribution_owner(contribution_uid: str, user_uid: str, status: str = None):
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

    if status:
        contribution_status = contribution_data.data[0].get("status")
        if contribution_status != status:
            error_message = f"Contribution {contribution_uid} is not {status}, but has status {contribution_status}."
            contribution_logger.error(error_message)
            raise InvalidPayloadError

    if contribution_data.data[0].get("course_owner_uid") != user_uid:
        error_message = (
            f"User {user_uid} is not the owner of contribution {contribution_uid}."
        )
        contribution_logger.error(error_message)
        raise InvalidPayloadError


def get_gdrive_folder_id(contribution_uid: str) -> str:
    try:
        contribution_data = (
            course_contribution_db.select("google_drive_folder_id")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
    except Exception as e:
        contribution_logger.error(
            f"Failed to retrieve contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    return contribution_data.data[0].get("google_drive_folder_id")


def update_google_sheet_data(contribution_uid: str, data: Gdrive_sheet_Data_List):

    # get sheet file id
    gdrive_service = get_gdrive_service()

    # Get folder id from contribution data
    try:
        contribution_response = (
            course_contribution_db.select("google_drive_folder_id, course_name")
            .eq("contribution_uid", contribution_uid)
            .limit(1)
            .execute()
        )
        if not contribution_response.data:
            raise general_errors.DataNotFoundError
    except Exception as e:
        contribution_logger.error(
            f"Failed to retrieve contribution {contribution_uid}: {e}"
        )
        raise general_errors.DatabaseError

    contribution_data = contribution_response.data[0]
    google_drive_folder_id = contribution_data.get("google_drive_folder_id")
    course_name = contribution_data.get("course_name")

    if not google_drive_folder_id:
        raise InvalidPayloadError

    try:
        drive_files_list = (
            gdrive_service.files()
            .list(
                q=f"'{google_drive_folder_id}' in parents and trashed = false",
                fields="files(id, name, mimeType, thumbnailLink, videoMediaMetadata)",
                supportsAllDrives=True,
                includeItemsFromAllDrives=True,
            )
            .execute()
            .get("files", [])
        )
    except HttpError as e:
        raise QueryError

    sheet_file_name = "課程檔案資訊"
    sheet_file_info = None

    contribution_logger.debug(
        f"Processing {len(drive_files_list)} files in Google Drive folder {google_drive_folder_id}."
    )

    contribution_logger.debug(drive_files_list)

    for f in drive_files_list:
        if (
            f["name"] == sheet_file_name
            and f["mimeType"] == "application/vnd.google-apps.spreadsheet"
        ):
            sheet_file_info = f

    if not sheet_file_info:
        raise DataNotFoundError

    # Get the sheet file ID
    sheet_file_id = sheet_file_info["id"]

    try:
        # Build Google Sheets service (using same credentials as Drive)
        sheets_service = build(
            "sheets", "v4", credentials=gdrive_service._http.credentials
        )

        # Prepare the data to write to the sheet
        # Headers row
        headers = ["順序", "檔案名稱", "影片標題", "影片副標題（可選）", "影片簡介"]

        # Data rows
        values = [headers]

        # Sort video list by order
        sorted_videos = sorted(data.video_list, key=lambda x: x.video_order)

        for video_data in sorted_videos:
            row = [
                video_data.video_order,
                video_data.file_name or "",
                video_data.video_title or "",
                video_data.summary or "",
                video_data.video_description or "",
            ]
            values.append(row)

        # Clear existing data and write new data
        # First, clear the sheet
        clear_request = {"ranges": ["A:E"]}  # Clear columns A to E
        sheets_service.spreadsheets().values().batchClear(
            spreadsheetId=sheet_file_id, body=clear_request
        ).execute()

        # Write new data
        body = {"values": values}

        result = (
            sheets_service.spreadsheets()
            .values()
            .update(
                spreadsheetId=sheet_file_id,
                range="A1",
                valueInputOption="RAW",
                body=body,
            )
            .execute()
        )

        contribution_logger.info(
            f"Successfully updated Google Sheet for contribution {contribution_uid}. "
            f"Updated {result.get('updatedCells', 0)} cells."
        )

        return {
            "success": True,
            "message": "Google Sheet updated successfully",
            "updated_rows": len(values),
            "updated_cells": result.get("updatedCells", 0),
        }

    except Exception as e:
        contribution_logger.error(
            f"Failed to update Google Sheet for contribution {contribution_uid}: {e}"
        )
        raise QueryError


def clean_gdrive_data(gdrive_submission_data):
    """Create a serializable copy of the data, excluding non-serializable objects"""
    import json

    def is_serializable(obj):
        """Check if an object is JSON serializable"""
        try:
            json.dumps(obj)
            return True
        except (TypeError, ValueError):
            return False

    def clean_data(data):
        """Recursively clean data to ensure JSON serialization"""
        if isinstance(data, dict):
            cleaned = {}
            for k, v in data.items():
                if k == "banner_stream":  # Skip banner_stream completely
                    continue
                cleaned_value = clean_data(v)
                if cleaned_value is not None:
                    cleaned[k] = cleaned_value
            return cleaned
        elif isinstance(data, list):
            return [clean_data(item) for item in data if clean_data(item) is not None]
        elif is_serializable(data):
            return data
        else:
            return None  # Skip non-serializable objects

    return clean_data(gdrive_submission_data)


async def create_course_for_contribution(
    payload, contribution_record, user_uid, group_id
):
    """Create course for contribution using specified group ID"""
    # Import here to avoid circular imports
    from app.utils.supabase import user_unlocked_courses_db, courses_db, user_roles_db
    from app.utils.transaction import add_transaction_record

    # Create course
    course_create_data = {
        "name": contribution_record.get("course_name", "未命名課程"),
        "description": contribution_record.get(
            "course_description", payload.course_description or ""
        ),
        "banner_uri": None,
        "view_scope": "public",
        "group_id": group_id,
        "enable": "FALSE",
    }

    try:
        course_creation_result = courses_db.insert(course_create_data).execute()
        if not course_creation_result.data:
            raise Exception("Failed to create course")

        course_id = course_creation_result.data[0]["id"]
        created_course_data = course_creation_result.data[0]

        # Add user to group 5 with appropriate roles if not already a member
        try:
            # Check if user already has roles in group 5
            existing_roles = (
                user_roles_db.select("role_id")
                .eq("uid", user_uid)
                .eq("group_id", group_id)
                .execute()
            )

            existing_role_ids = (
                [role["role_id"] for role in existing_roles.data]
                if existing_roles.data
                else []
            )

            # Add contributor roles (6 and 7) if not already present
            roles_to_add = []
            if 6 not in existing_role_ids:  # Contributor role
                roles_to_add.append(
                    {"uid": user_uid, "group_id": group_id, "role_id": 6}
                )
            if 7 not in existing_role_ids:  # Content creator role
                roles_to_add.append(
                    {"uid": user_uid, "group_id": group_id, "role_id": 7}
                )

            if roles_to_add:
                user_roles_db.insert(roles_to_add).execute()
                contribution_logger.info(
                    f"Added user {user_uid} to group {group_id} with roles: {[r['role_id'] for r in roles_to_add]}"
                )
        except Exception as e:
            contribution_logger.error(
                f"Failed to add user {user_uid} to group {group_id}: {e}"
            )
            # Don't fail the course creation if role assignment fails

        # Process tutors if available
        course_tutors = contribution_record.get("course_tutor", [])
        if course_tutors:
            try:
                from app.endpoints.courses.services import (
                    update_tutors,
                    get_course_tutors_by_course_id,
                )

                tutor_ids = process_contribution_tutors(course_tutors)
                if tutor_ids:
                    update_tutors(course_id, tutor_ids)
                    created_course_data["tutors"] = get_course_tutors_by_course_id(
                        course_id
                    )
                    contribution_logger.info(
                        f"Successfully processed {len(tutor_ids)} tutors for course {course_id}"
                    )
            except Exception as e:
                contribution_logger.error(
                    f"Failed to process tutors for course {course_id}: {e}"
                )

        # Add course owner unlock transaction
        tx_record_data = {
            "tx_type": "course_unlock",
            "course_id": course_id,
            "note": "owner_unlock",
        }

        tx_data = add_transaction_record(
            from_uid=user_uid,
            to_uid="course_unlock",
            value=0,
            data=tx_record_data,
        )

        # Unlock course for owner
        user_unlocked_courses_db.insert(
            {
                "uid": user_uid,
                "course_id": course_id,
                "txid": tx_data["txid"],
            }
        ).execute()

        contribution_logger.info(
            f"Successfully created course {course_id} in group {group_id}"
        )

        return created_course_data

    except Exception as e:
        contribution_logger.error(f"Failed to create course: {e}")
        raise general_errors.DatabaseError


async def create_group_and_course(payload, contribution_record, user_uid):
    """Create group and course concurrently"""
    # Create group
    group_creation_payload = Group_Creation_Data(
        name=payload.group_name,
        description=payload.group_description,
    )
    group_data = create_group(group_creation_payload, user_uid)

    # Import here to avoid circular imports
    from app.utils.supabase import user_unlocked_courses_db, courses_db
    from app.utils.transaction import add_transaction_record

    # Create course
    course_create_data = {
        "name": contribution_record.get("course_name"),
        "description": contribution_record.get("course_description"),
        "banner_uri": None,
        "view_scope": "public",
        "group_id": 5,  # Use group 5 for all contributions
        "enable": "FALSE",
    }

    try:
        course_creation_result = courses_db.insert(course_create_data).execute()
        if not course_creation_result.data:
            raise Exception("Failed to create course")

        course_id = course_creation_result.data[0]["id"]
        created_course_data = course_creation_result.data[0]

        # Process tutors if available
        course_tutors = contribution_record.get("course_tutor", [])
        if course_tutors:
            try:
                from app.endpoints.courses.services import (
                    update_tutors,
                    get_course_tutors_by_course_id,
                )

                tutor_ids = process_contribution_tutors(course_tutors)
                if tutor_ids:
                    update_tutors(course_id, tutor_ids)
                    created_course_data["tutors"] = get_course_tutors_by_course_id(
                        course_id
                    )
                    contribution_logger.info(
                        f"Successfully processed {len(tutor_ids)} tutors for course {course_id}"
                    )
            except Exception as e:
                contribution_logger.error(
                    f"Failed to process tutors for course {course_id}: {e}"
                )

        # Add course owner unlock transaction
        tx_record_data = {
            "tx_type": "course_unlock",
            "course_id": course_id,
            "note": "owner_unlock",
        }

        tx_data = add_transaction_record(
            from_uid=user_uid,
            to_uid="course_unlock",
            value=0,
            data=tx_record_data,
        )

        # Unlock course for owner
        user_unlocked_courses_db.insert(
            {
                "uid": user_uid,
                "course_id": course_id,
                "txid": tx_data["txid"],
            }
        ).execute()

        contribution_logger.info(f"Successfully created course {course_id}")

        return group_data, created_course_data

    except Exception as e:
        contribution_logger.error(f"Failed to create course: {e}")
        raise general_errors.DatabaseError


async def process_banners_and_uploads(
    contribution_uid, group_id, course_id, user_uid, serializable_data
):
    """Background task to handle banner generation and file upload tasks"""
    try:
        # Generate banners concurrently
        channel_banner_task = asyncio.create_task(
            generate_and_upload_banner(
                contribution_uid, group_id, course_id, user_uid, "channel"
            )
        )
        course_banner_task = asyncio.create_task(
            generate_and_upload_banner(
                contribution_uid, group_id, course_id, user_uid, "course"
            )
        )

        # Wait for banner generation to complete
        channel_banner_uri, course_banner_uri = await asyncio.gather(
            channel_banner_task, course_banner_task, return_exceptions=True
        )

        # Update database with banner URIs
        if isinstance(channel_banner_uri, str):
            from app.utils.supabase import groups_db

            groups_db.update({"banner_uri": channel_banner_uri}).eq(
                "id", group_id
            ).execute()

        if isinstance(course_banner_uri, str):
            from app.utils.supabase import courses_db

            courses_db.update({"banner_uri": course_banner_uri}).eq(
                "id", course_id
            ).execute()

        # Create upload tasks for videos
        if serializable_data and "valid_video_list" in serializable_data:
            videos_to_process = serializable_data["valid_video_list"]
            for video in videos_to_process:
                if "file_id" in video:
                    task_payload = File_Upload_Data(
                        google_drive_file_id=video["file_id"],
                        file_name=video.get("file_name"),
                        code=config.PASSCODE,
                    )
                    create_upload_task(contribution_uid, task_payload)

        # Disable Google Drive folder edit permission
        disable_google_drive_folder_edit_permission(contribution_uid)

        contribution_logger.info(
            f"Background processing completed for contribution {contribution_uid}"
        )

    except Exception as e:
        contribution_logger.error(
            f"Background processing failed for contribution {contribution_uid}: {e}"
        )


async def generate_and_upload_banner(
    contribution_uid, group_id, course_id, user_uid, banner_type
):
    """Generate and upload banner (channel or course)"""
    try:
        contribution_logger.info(
            f"Generating {banner_type} banner for contribution {contribution_uid}..."
        )

        # Generate banner
        image_stream = get_banner(contribution_uid, banner_type)

        if image_stream:
            # Upload photo and get its id and uri
            from app.utils.cloudflare.r2 import upload_photo_from_stream
            from app.utils.supabase import group_images_db

            banner_photo_data = upload_photo_from_stream(image_stream, group_id)
            banner_uri = banner_photo_data["uri"]

            # Create a record in the group_images table
            title = "Channel Banner" if banner_type == "channel" else f"Course Banner"
            group_images_db.insert(
                {
                    "group_id": group_id,
                    "image_id": banner_photo_data["id"],
                    "image_uri": banner_uri,
                    "upload_by": user_uid,
                    "title": title,
                }
            ).execute()

            contribution_logger.info(
                f"Successfully generated and uploaded {banner_type} banner"
            )

            return banner_uri

    except Exception as e:
        contribution_logger.error(
            f"Failed to generate and upload {banner_type} banner: {e}"
        )
        return None
