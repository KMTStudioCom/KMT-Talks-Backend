import jwt
import supabase
import time

from fastapi import APIRouter, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from passlib.context import CryptContext

from app.utils.supabase import user_info_db, auth, kmt_studio_auth, user_roles_db
from app.utils.config import config
from app.utils.logger import logger
from app.utils.permission import get_global_roles
from app.utils import errors as general_errors

from .schemas import User_Data

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

auth_logger = logger.getChild("auth")


def verify_external_token(token: HTTPAuthorizationCredentials) -> User_Data:

    try:
        user_data = kmt_studio_auth.get_user(token).user
    except Exception as e:
        auth_logger.error(f"Failed to verify external token: {e}")
        raise general_errors.InvalidToken
    email = user_data.email
    user_metadata = user_data.user_metadata
    external_uid = user_data.id
    name = user_metadata.get("name")  # 使用 get 方法，以防 key 不存在
    full_name = user_metadata.get("full_name")
    avatar_uri = user_metadata.get("avatar_url")

    response = User_Data(
        uid=external_uid, email=email, full_name=full_name, avatar_uri=avatar_uri
    )

    return response


def query_user_info(uid: str) -> bool:
    try:
        user = (
            user_info_db.select("name", "email", count="exact").eq("uid", uid).execute()
        )
    except Exception as e:
        auth_logger.error(f"Failed to query user info for uid {uid}: {e}")
        raise general_errors.UserQueryError

    if user.count < 1:
        return False
    return True


# def _register_user(data: User_Data):
#     try:
#         _data = user_info
def register_user(data: User_Data):

    try:
        user_info = user_info_db.insert(
            {
                "uid": data.uid,
                "email": data.email,
                "name": data.full_name,
                "avatar_uri": data.avatar_uri,
            }
        ).execute()

        user_roles_db.insert({"uid": data.uid, "group_id": 0, "role_id": 1}).execute()

    except Exception as e:
        auth_logger.error(f"Failed to register user {data.uid}: {e}")
        raise general_errors.UserCreateError

    response = user_info

    return response


def issue_jwt_token(data: User_Data):

    global_roles = get_global_roles(data.uid)

    try:
        payload = {
            "uid": data.uid,
            "email": data.email,
            "exp": int(time.time()) + (int(config.JWT_EXPIRE_MINUTES) * 60),
            "avatar_uri": data.avatar_uri,
            "full_name": data.full_name,
            "global_roles": global_roles,
        }
    except Exception as e:
        auth_logger.error(f"Failed to create payload for user {data.uid}: {e}")
        raise general_errors.PayloadParseError

    try:
        encoded_jwt = jwt.encode(payload, config.JWT_SECRET, algorithm="HS256")
    except Exception as e:
        auth_logger.error(f"Failed to issue JWT for user {data.uid}: {e}")
        raise general_errors.JWTIssueError

    response = {
        "access_token": encoded_jwt,
        "token_type": "bearer",
        "global_roles": global_roles,
    }

    return response
