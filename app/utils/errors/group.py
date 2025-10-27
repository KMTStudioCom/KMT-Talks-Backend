from fastapi import HTTPException, status

# Group Errors
GroupQueryError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Group Query Error."
)
GroupNotFoundError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Group Not Found."
)
GroupCreateError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create group."
)
GroupUpdateError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Group Update Error."
)

# Role Errors
RoleNotFoundError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Role Not Found."
)
RoleAlreadyGrantedError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Role Already Granted."
)
RoleNotGrantedError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Role Not Granted."
)
UserRoleUpdateError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    detail="Failed to update user role.",
)
