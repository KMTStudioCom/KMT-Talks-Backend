from fastapi import HTTPException, status

# User Errors
UserCreateError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="User Creation Error."
)
UserQueryError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="User Query Error."
)
UserNotFoundError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="User Not Found."
)
UserAlreadyInWaitlistError = HTTPException(
    status_code=status.HTTP_409_CONFLICT, detail="User Already In Waitlist."
)
AlreadyCheckedInError = HTTPException(
    status_code=status.HTTP_409_CONFLICT, detail="Already Checked In."
)
InsufficientBalanceError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient Balance."
)
