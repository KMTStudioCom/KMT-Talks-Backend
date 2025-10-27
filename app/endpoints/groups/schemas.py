from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr
from enum import Enum
from app.endpoints.tags.schemas import Tag_data


class User_Data(BaseModel):
    email: EmailStr
    user_metadata: dict
    external_token: str
    name: str = Field(default=None)
    full_name: str = Field(default=None)


class View_Scope(Enum):
    public = "public"
    private = "private"


class Group_Creation_Data(BaseModel):
    # required
    name: str
    view_scope: View_Scope = Field(default=View_Scope.public)
    # optional
    description: Optional[str] = None
    banner_uri: Optional[str] = None
    icon_uri: Optional[str] = None
    tags: Optional[List[int]] = None

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Python Enthusiasts",
                "view_scope": "public",
                "description": "A group for developers passionate about Python.",
                "banner_uri": "https://example.com/banners/python_group.png",
                "icon_uri": "https://example.com/icons/python_group.png",
                "tags": [1, 5],
            }
        }


class Image_data(BaseModel):
    id: int
    created_at: datetime
    group_id: int
    image_id: str
    description: Optional[str] = None
    title: Optional[str] = None
    image_uri: str
    upload_by: str

    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "created_at": "2023-02-01T10:00:00Z",
                "group_id": 1,
                "image_id": "img_abc123",
                "description": "Group event photo.",
                "title": "January Meetup",
                "image_uri": "https://cdn.example.com/images/img_abc123.jpg",
                "upload_by": "user_xyz789",
            }
        }


class Image_query_data(BaseModel):
    data: List[Image_data]
    count: int

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "id": 1,
                        "created_at": "2023-02-01T10:00:00Z",
                        "group_id": 1,
                        "image_id": "img_abc123",
                        "description": "Group event photo.",
                        "title": "January Meetup",
                        "image_uri": "https://cdn.example.com/images/img_abc123.jpg",
                        "upload_by": "user_xyz789",
                    }
                ],
                "count": 1,
            }
        }


class Role_info_data(BaseModel):
    id: int
    name: str

    class Config:
        json_schema_extra = {"example": {"id": 1, "name": "member"}}


class User_info_data(BaseModel):
    uid: str
    name: str
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    enable: bool
    avatar_uri: Optional[str] = None
    created_at: datetime
    roles: List[Role_info_data]

    class Config:
        json_schema_extra = {
            "example": {
                "uid": "user_xyz789",
                "name": "johndoe",
                "email": "john.doe@example.com",
                "full_name": "John Doe",
                "enable": True,
                "avatar_uri": "https://example.com/avatars/johndoe.png",
                "created_at": "2023-01-01T08:00:00Z",
                "roles": [{"id": 1, "name": "member"}],
            }
        }


class Members_query_response_data(BaseModel):
    data: List[User_info_data]
    count: int

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "uid": "user_xyz789",
                        "name": "johndoe",
                        "email": "john.doe@example.com",
                        "full_name": "John Doe",
                        "enable": True,
                        "avatar_uri": "https://example.com/avatars/johndoe.png",
                        "created_at": "2023-01-01T08:00:00Z",
                        "roles": [{"id": 1, "name": "member"}],
                    }
                ],
                "count": 1,
            }
        }


class Group_data(BaseModel):
    id: int
    created_at: datetime
    name: str
    description: Optional[str] = None
    owner: str
    enable: bool
    banner_uri: Optional[str] = None
    icon_uri: Optional[str] = None
    tags: Optional[List[Tag_data]] = None
    view_scope: str

    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "created_at": "2023-02-01T09:00:00Z",
                "name": "Python Enthusiasts",
                "description": "A group for developers passionate about Python.",
                "owner": "user_abc123",
                "enable": True,
                "banner_uri": "https://example.com/banners/python_group.png",
                "icon_uri": "https://example.com/icons/python_group.png",
                "tags": [
                    {"id": 1, "name": "Python", "created_at": "2023-01-01T09:00:00Z"}
                ],
                "view_scope": "public",
            }
        }


class Group_query_data(BaseModel):
    data: List[Group_data]
    count: int

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "id": 1,
                        "created_at": "2023-02-01T09:00:00Z",
                        "name": "Python Enthusiasts",
                        "description": "A group for developers passionate about Python.",
                        "owner": "user_abc123",
                        "enable": True,
                        "banner_uri": "https://example.com/banners/python_group.png",
                        "icon_uri": "https://example.com/icons/python_group.png",
                        "tags": [],
                        "view_scope": "public",
                    }
                ],
                "count": 1,
            }
        }
