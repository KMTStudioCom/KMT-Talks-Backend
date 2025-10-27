from fastapi import HTTPException, status

# General Errors
NotFoundError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Resource Not Found."
)

# Category Errors
CategoryNotFoundError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Category Not Found."
)
CategoryAlreadyExistError = HTTPException(
    status_code=status.HTTP_409_CONFLICT, detail="Category Already Exist."
)

# Tag Errors
TagNotExistsError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Tag Not Exists."
)

# Tutor Errors
TutorNotExistsError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Tutor Not Exists."
)

# Image Errors
ImageNotExistsError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Image Not Exists."
)
