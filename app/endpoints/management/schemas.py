from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, EmailStr
from enum import Enum
from datetime import datetime


class Landing_page_data(BaseModel):
    id: int
    created_at: datetime
    data: dict
    enable: bool


class Landing_page_payload_data(BaseModel):
    title: str
    description: str
    type: str
    courses: Optional[List[int]] = None
    max_courses: Optional[int] = None


class User_info_data(BaseModel):
    uid: str
    name: str
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    enable: bool
    avatar_uri: Optional[str] = None
    created_at: datetime


class Roles_data(BaseModel):
    id: int
    name: str


class Group_info_data(BaseModel):
    id: int
    name: str
    description: Optional[str]
    owner: str
    enable: bool
    banner_uri: Optional[str]
    icon_uri: Optional[str]
    tags: Optional[List[str]]
    view_scope: str
    roles: List[Roles_data]


class User_info_and_groups_data(BaseModel):
    user_info: User_info_data
    private_courses: List[int]
    groups_and_roles: List[Group_info_data]


class CourseData(BaseModel):
    """課程資料模型"""

    id: int
    name: str
    description: Optional[str] = None
    banner_uri: Optional[str] = None
    tutors: Optional[List[Dict[str, Any]]] = None
    tags: Optional[List[Dict[str, Any]]] = None
    view_scope: str
    group_id: int
    enable: bool


class LandingPageBlock(BaseModel):
    """著陸頁區塊模型"""

    title: str
    description: str
    type: str
    courses: Optional[List[CourseData]] = None


class LandingPageResponse(BaseModel):
    """著陸頁響應模型"""

    data: List[LandingPageBlock]

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "title": "推薦課程",
                        "description": "為您精選的頂級課程",
                        "type": "manual",
                        "courses": [
                            {
                                "id": 1,
                                "name": "Python基礎教程",
                                "description": "從零開始學習Python編程",
                                "banner_uri": "https://example.com/banner1.jpg",
                                "tutors": [{"id": 1, "name": "張教授"}],
                                "tags": [
                                    {"id": 1, "name": "編程"},
                                    {"id": 2, "name": "初學者"},
                                ],
                                "view_scope": "public",
                                "group_id": 1,
                                "enable": True,
                            }
                        ],
                    },
                    {
                        "title": "最新上線",
                        "description": "最新發布的課程",
                        "type": "latest",
                        "courses": [
                            {
                                "id": 2,
                                "name": "數據分析實戰",
                                "description": "使用Python進行數據分析",
                                "banner_uri": "https://example.com/banner2.jpg",
                                "tutors": [{"id": 2, "name": "李教授"}],
                                "tags": [
                                    {"id": 3, "name": "數據分析"},
                                    {"id": 4, "name": "Python"},
                                ],
                                "view_scope": "public",
                                "group_id": 1,
                                "enable": True,
                            }
                        ],
                    },
                ]
            }
        }


class LandingPageUpdateResponse(BaseModel):
    """著陸頁更新響應模型"""

    id: int
    created_at: datetime
    data: Dict[str, Any]
    enable: bool

    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "created_at": "2023-01-01T00:00:00Z",
                "data": {
                    "data": [
                        {
                            "title": "推薦課程",
                            "description": "為您精選的頂級課程",
                            "type": "manual",
                            "courses": [1, 2, 3],
                        },
                        {
                            "title": "最新上線",
                            "description": "最新發布的課程",
                            "type": "latest",
                            "max_courses": 5,
                        },
                    ]
                },
                "enable": True,
            }
        }


class LandingPageHistoryItem(BaseModel):
    """著陸頁歷史項目模型"""

    id: int
    created_at: datetime
    enable: bool


class LandingPageHistoryResponse(BaseModel):
    """著陸頁歷史響應模型"""

    data: List[LandingPageHistoryItem]
    count: int

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {"id": 1, "created_at": "2023-01-01T00:00:00Z", "enable": True},
                    {"id": 2, "created_at": "2023-01-15T00:00:00Z", "enable": False},
                ],
                "count": 2,
            }
        }


class PermissionData(BaseModel):
    """權限數據模型"""

    id: int
    name: str
    description: str


class PermissionResponse(BaseModel):
    """權限響應模型"""

    data: List[PermissionData]

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "id": 1,
                        "name": "UPDATE_LANDING_PAGE",
                        "description": "允許更新著陸頁",
                    },
                    {
                        "id": 2,
                        "name": "COUPON_MANAGEMENT",
                        "description": "允許管理優惠券",
                    },
                ]
            }
        }


class PermissionDetailResponse(BaseModel):
    """權限詳情響應模型"""

    id: int
    name: str
    description: str

    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "name": "UPDATE_LANDING_PAGE",
                "description": "允許更新著陸頁",
            }
        }
