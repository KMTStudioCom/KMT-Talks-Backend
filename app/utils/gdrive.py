import json
import io

from fastapi import UploadFile
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseUpload
from app.utils.config import config
from app.utils.logger import logger

gdrive_logger = logger.getChild("gdrive")

SCOPES = ["https://www.googleapis.com/auth/drive"]


def get_gdrive_service():
    """
    Initialises and returns a Google Drive API service client.

    Uses service account credentials from the application configuration.

    Returns:
        A Google Drive API service object if successful, otherwise None.
    """
    creds_info = json.loads(config.GOOGLE_SERVICE_ACCOUNT_CREDENTIALS)
    if not creds_info:
        gdrive_logger.error("Google service account credentials are not configured.")
        return None

    try:
        gdrive_logger.info(f"Initializing Google Drive service with scopes: {SCOPES}")
        gdrive_logger.info(
            f"Service account email: {creds_info.get('client_email', 'Unknown')}"
        )

        creds = service_account.Credentials.from_service_account_info(
            creds_info, scopes=SCOPES
        )
        service = build("drive", "v3", credentials=creds)
        gdrive_logger.info("Google Drive service initialized successfully")
        return service
    except json.JSONDecodeError:
        gdrive_logger.error("Failed to parse Google service account credentials.")
        return None
    except Exception as e:
        gdrive_logger.error(
            f"An unexpected error occurred during Google Drive service initialisation: {e}"
        )
        return None


def create_shared_folder(service, folder_name: str) -> dict | None:
    """
    Creates a new folder in Google Drive and makes it shareable.

    Args:
        service: The authenticated Google Drive API service object.
        folder_name: The name for the new folder.

    Returns:
        A dictionary containing the folder ID and shareable link, or None on failure.
    """
    try:
        PARENT_FOLDER_ID = config.GOOGLE_DRIVE_FOLDER_ID

        # Step 1: Create the new folder
        folder_metadata = {
            "name": folder_name,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [PARENT_FOLDER_ID],
        }
        folder = (
            service.files()
            .create(
                body=folder_metadata,
                fields="id",
                supportsAllDrives=True,
            )
            .execute()
        )
        folder_id = folder.get("id")
        gdrive_logger.info(
            f"Folder '{folder_name}' created successfully with ID: {folder_id}"
        )

        # Step 2: Create a shareable link for the new folder
        permission = {"type": "anyone", "role": "writer"}
        service.permissions().create(
            fileId=folder_id,
            body=permission,
            supportsAllDrives=True,
        ).execute()

        folder_info = (
            service.files()
            .get(
                fileId=folder_id,
                fields="webViewLink",
                supportsAllDrives=True,
            )
            .execute()
        )
        shareable_link = folder_info.get("webViewLink")
        gdrive_logger.info(f"Shareable link created: {shareable_link}")

        return {"id": folder_id, "link": shareable_link}

    except HttpError as error:
        gdrive_logger.error(
            f"An error occurred while creating a shared folder: {error}"
        )
        return None
    except Exception as e:
        gdrive_logger.error(f"An unexpected error occurred: {e}")
        return None


def upload_file_to_gdrive(
    file: UploadFile, folder_id: str, file_name: str
) -> dict | None:
    """
    Upload a file to Google Drive.

    Args:
        service: The authenticated Google Drive API service object.
        file: The UploadFile object from FastAPI containing the file data.
        folder_id: The ID of the Google Drive folder where the file should be uploaded.

    Returns:
        A dictionary containing the file ID and shareable link, or None on failure.
    """
    try:
        # Read file content
        file_content = file.file.read()
        file.file.seek(0)  # Reset file pointer for potential future reads

        # Create a BytesIO object for the upload
        file_io = io.BytesIO(file_content)

        # Determine MIME type
        mime_type = file.content_type or "application/octet-stream"

        if not file_name:
            file_name = file.filename

        # Create file metadata
        file_metadata = {"name": file_name, "parents": [folder_id]}

    except Exception as e:
        gdrive_logger.error(
            f"An unexpected error occurred while uploading file '{file.filename}': {e}"
        )
        return None

    try:
        # Create media upload object
        media = MediaIoBaseUpload(file_io, mimetype=mime_type, resumable=True)

        gdrive_logger.info(
            f"Uploading file '{file.filename}' to folder ID: {folder_id}"
        )

        service = get_gdrive_service()

        if not service:
            gdrive_logger.error("Failed to get Google Drive service")
            return None

        # Upload the file
        uploaded_file = (
            service.files()
            .create(
                body=file_metadata,
                media_body=media,
                fields="id,webViewLink,webContentLink",
                supportsAllDrives=True,
            )
            .execute()
        )

    except Exception as e:
        gdrive_logger.error(
            f"An unexpected error occurred while uploading file '{file.filename}': {e}"
        )
        return None

    file_id = uploaded_file.get("id")
    view_link = uploaded_file.get("webViewLink")
    download_link = uploaded_file.get("webContentLink")

    gdrive_logger.info(
        f"File '{file.filename}' uploaded successfully with ID: {file_id}"
    )

    # Create a shareable link (anyone with link can view)
    try:
        permission = {"type": "anyone", "role": "reader"}
        service.permissions().create(
            fileId=file_id, body=permission, supportsAllDrives=True
        ).execute()

        gdrive_logger.info(f"Shareable permission created for file: {file_id}")

    except HttpError as perm_error:
        gdrive_logger.warning(
            f"Failed to create shareable permission for file {file_id}: {perm_error}"
        )

    return {
        "id": file_id,
        "filename": file_name,
        "mime_type": mime_type,
        "size": len(file_content),
        "view_link": view_link,
        "download_link": download_link,
    }
