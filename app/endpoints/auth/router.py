import jwt

from fastapi import APIRouter, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.utils.access.main import verify_token
from app.utils.redis import add_blacklist_token, is_token_blacklisted
from app.utils.logger import logger

from .services import (
    verify_external_token,
    query_user_info,
    register_user,
    issue_jwt_token,
)
from .schemas import Token_issue_data, User_Data


router = APIRouter()


@router.post("/verify_and_issue", tags=["auth", "user"])
async def verify_and_issue(
    token: HTTPAuthorizationCredentials = Depends(HTTPBearer()),
) -> Token_issue_data:
    """
    Verifies an external token and issues a new internal JWT.

    Functionality:
    - Validates an external authentication token (e.g., from a third-party provider).
    - If the user does not exist in the local database, it registers them.
    - Issues a new JWT access token for use with this application's APIs.

    Parameters:
    - token: The external token, passed as a Bearer token in the Authorization header.

    Usage:
    This is the primary login endpoint. The client should send the external provider's token to receive an application-specific JWT.

    Returns:
    - A `Token_issue_data` object containing the new `access_token`, `token_type`, and the user's `global_roles`.

    Error handling:
    - Raises `InvalidToken` if the external token is invalid or cannot be verified.
    - Raises `UserCreateError` if user registration fails.
    - Raises `JWTIssueError` if the internal JWT cannot be created.
    """

    token_str = token.credentials

    payload: User_Data = verify_external_token(token_str)

    if query_user_info(payload.uid) == False:
        register_user(payload)

    response = issue_jwt_token(payload)

    return response


@router.get("/refresh", tags=["auth", "user"])
async def refresh(token_payload: User_Data = Depends(verify_token)) -> Token_issue_data:
    """
    Refreshes an existing JWT, issuing a new one with an updated expiration time.

    Functionality:
    - Takes a valid, non-expired JWT.
    - Issues a new JWT with the same payload but a new expiration timestamp.

    Parameters:
    - token_payload: The payload of the existing valid JWT, automatically extracted by the `verify_token` dependency.

    Usage:
    Requires a valid user authentication token. Clients can call this endpoint periodically to maintain an active session without requiring the user to log in again.

    Returns:
    - A `Token_issue_data` object containing the new `access_token`, `token_type`, and `global_roles`.

    Error handling:
    - Raises `InvalidToken` if the provided token is invalid or expired (handled by `verify_token`).
    - Raises `JWTIssueError` if the new JWT cannot be created.
    """

    response = issue_jwt_token(token_payload)

    return response


@router.post("/logout", tags=["auth", "user"])
async def logout(
    token_payload: User_Data = Depends(verify_token),
    token: HTTPAuthorizationCredentials = Depends(HTTPBearer()),
) -> bool:
    """
    Logs out the user by blacklisting the current JWT.

    Functionality:
    - Adds the provided JWT to a blacklist (e.g., in Redis).
    - Once blacklisted, the token can no longer be used for authentication.

    Parameters:
    - token_payload: The payload of the JWT to be blacklisted, verified by `verify_token`.
    - token: The raw JWT credential, passed as a Bearer token.

    Usage:
    Requires a valid user authentication token. The client should call this endpoint when the user logs out and discard the token.

    Returns:
    - `True` if the token was successfully blacklisted.

    Error handling:
    - Raises `InvalidToken` if the provided token is invalid (handled by `verify_token`).
    - May raise a Redis-related error if the token cannot be added to the blacklist.
    """

    token = token.credentials

    add_blacklist_token(token)

    return True


### ============ BELOW DEV ONLY ====================


# @router.post("/DEV_ONLY/issue_jwt")
# async def DEV_issue_jwt(payload: User_Data):

#     _access_token = issue_jwt_token(payload)

#     return _access_token


# @router.post("/DEV_ONLY/verify_token")
# async def verify_token(token: HTTPAuthorizationCredentials = Depends(HTTPBearer())):

#         token_str = token.credentials

#         payload = verify_jwt_token(token_str)

#         return payload

# @router.post("/DEV_ONLY/verify_and_issue")
# async def DEV_verify_and_issue(token: HTTPAuthorizationCredentials = Depends(verify_external_token)):

#     # if query_user_info(payload.external_token) == False:
#     #     register_user(payload)

#     access_token = issue_jwt(payload)

#     global_roles = get_global_roles(payload.external_token)

#     response = {
#         "access_token": access_token,
#         "token_type": "bearer",
#         "global_roles": global_roles
#     }

#     print(token)

#     return token
