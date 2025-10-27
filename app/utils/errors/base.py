from fastapi import HTTPException, status

# General & System Errors
InvalidToken = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Token."
)
PermissionDeniedError = HTTPException(
    status_code=status.HTTP_403_FORBIDDEN, detail="Not Enough Permission."
)
DatabaseError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Database Error."
)
QueryError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Query Error."
)
ParseError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Parse Error."
)
NotExistsError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Not Exists."
)
DataNotFoundError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Data Not Found."
)
EmptyPayloadError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Empty Payload."
)
AlreadyExistsError = HTTPException(
    status_code=status.HTTP_409_CONFLICT, detail="Already Exists."
)
InvalidUUIDError = HTTPException(
    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid UUID."
)
InvalidPayloadError = HTTPException(
    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid Payload."
)
ValidationError = HTTPException(
    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Validation Error."
)
InvalidSubmissionStatusError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Submission Status."
)

# External Services
r2Error = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="R2 Error."
)
RedisError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Redis Error."
)
