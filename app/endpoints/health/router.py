import jwt
from fastapi import APIRouter

from app.utils.supabase import roles_db

router = APIRouter()


@router.get("/")
async def get_health():
    """
    Health check endpoint to verify API and database connectivity.

    Functionality:
    - Performs a simple database query to check if the database is accessible
    - Returns a status indicating whether the system is functioning properly

    Parameters:
    - None

    Usage:
    This endpoint can be called without authentication.

    Returns:
    - If healthy: {"status": "ok"}
    - If error: {"status": "error", "message": error details}
    """

    try:
        db_status = roles_db.select("id").limit(1).execute()
    except Exception as e:
        return {"status": "error", "message": str(e)}

    return {"status": "ok"}
