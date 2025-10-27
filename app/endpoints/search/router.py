"""
search by name

"""

from fastapi import APIRouter, Depends

from app.utils.logger import logger
from app.utils.access import verify_token, Token_Data
from app.utils.activity.course import recored_content_view
from app.utils import errors as general_errors

router = APIRouter()
activity_logger = logger.getChild("activity")


@router.post("/todo/search")
async def search(
    search_payload: str,
    # token_payload: User_Data = Depends(verify_token),
):
    """
    Performs a global search across different types of content. (Placeholder)

    Functionality:
    - This is a placeholder endpoint for a future global search feature.

    Parameters:
    - search_payload: The string to search for.

    Usage:
    This endpoint is not yet implemented.

    Returns:
    - The `search_payload` string as a placeholder.
    """
    return search_payload
