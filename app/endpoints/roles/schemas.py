from uuid import UUID
from pydantic import BaseModel, Field, EmailStr
from enum import Enum
from typing import List, Union


class User_Data(BaseModel):
    email: EmailStr
    user_metadata: dict
    external_token: str
    name: str = Field(default=None)
    full_name: str = Field(default=None)


class View_Scope(Enum):
    public = "public"
    private = "private"


class Role_creation_data(BaseModel):
    # required
    name: str = Field(default=None)

    class Config:
        json_schema_extra = {"example": {"name": "moderator"}}


class Permission_data(BaseModel):
    permission_id: int
    action: str
    description: str | None

    class Config:
        json_schema_extra = {
            "example": {
                "permission_id": 1,
                "action": "DELETE_CONTENT",
                "description": "Allows deleting content within a group.",
            }
        }


class Role_info_data(BaseModel):
    name: str
    role_id: int
    permissions: List[Permission_data]

    class Config:
        json_schema_extra = {
            "example": {
                "name": "admin",
                "role_id": 4,
                "permissions": [
                    {
                        "permission_id": 1,
                        "action": "DELETE_CONTENT",
                        "description": "Allows deleting content.",
                    }
                ],
            }
        }


class Role_query_response_data(BaseModel):
    data: List[Role_info_data]

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "name": "admin",
                        "role_id": 4,
                        "permissions": [
                            {
                                "permission_id": 1,
                                "action": "DELETE_CONTENT",
                                "description": "Allows deleting content.",
                            }
                        ],
                    }
                ]
            }
        }


class Role_grant_data(BaseModel):
    target_uid: UUID
    target_group_id: int
    role_payload: Union[str, int]

    class Config:
        json_schema_extra = {
            "example": {
                "target_uid": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
                "target_group_id": 1,
                "role_payload": "moderator",
            }
        }


class Role_revoke_data(BaseModel):
    target_uid: str
    target_group_id: int
    role_payload: Union[str, int]

    class Config:
        json_schema_extra = {
            "example": {
                "target_uid": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
                "target_group_id": 1,
                "role_payload": 5,
            }
        }


class Role_grant_response_data(BaseModel):
    status: str
    user_id: str
    group_id: int
    roles: List[Role_info_data]

    class Config:
        json_schema_extra = {
            "example": {
                "status": "success",
                "user_id": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
                "group_id": 1,
                "roles": [{"name": "member", "role_id": 1, "permissions": []}],
            }
        }


class Role_revoke_response_data(BaseModel):
    status: str
    user_id: str
    group_id: int
    roles: List[Role_info_data]

    class Config:
        json_schema_extra = {
            "example": {
                "status": "success",
                "user_id": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
                "group_id": 1,
                "roles": [],
            }
        }
