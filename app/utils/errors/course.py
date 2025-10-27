from fastapi import HTTPException, status

# Course Errors
CourseCreateError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Course Creation Error."
)
CourseNotFoundError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Course Not Found."
)
CourseNotUnlockedError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Course Not Unlocked."
)
CourseAlreadyUnlockedError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Course Already Unlocked."
)

# Content Errors
ContentError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Content Error."
)
ContentNotReadyError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Content Not Ready."
)
ContentNotAvailableError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Content Not Available."
)
ContentAlreadyUploadedError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Content Already Uploaded."
)
UpdateContentDataValidationError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST,
    detail="Update Content Data Validation Error.",
)
UpdateContentOrderError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    detail="Update Content Order Error.",
)

# Contribution Errors
SubmissionNotPendingError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Submission Not Pending."
)
SubmissionNotFoundError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Submission Not Found."
)
