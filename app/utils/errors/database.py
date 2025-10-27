from fastapi import HTTPException, status

UpdateContentOrderError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    detail="Update Content Order Error.",
)
