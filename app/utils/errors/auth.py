from fastapi import HTTPException, status

# Auth Errors
JWTIssueError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="JWT Issue Error."
)
SelfRevokeError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Self Revoke Error."
)
LoginError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Login Error."
)
InvalidToken = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Token."
)
PermissionDenied = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="Not Enough Permission."
)
SignupError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    detail="Internal Signup Database Error.",
)
