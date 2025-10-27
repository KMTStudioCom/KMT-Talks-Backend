from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, EmailStr, PositiveInt
from enum import Enum
from datetime import datetime, date

from app.utils.config import config
from app.endpoints.tutors.schemas import Tutor_data
from app.endpoints.tags.schemas import Tag_data
from app.endpoints.category.schemas import Category_data


class User_Data(BaseModel):
    email: EmailStr
    user_metadata: dict
    external_token: str
    name: str = Field(default=None)
    full_name: str = Field(default=None)


class View_Scope(Enum):
    public = "public"
    group = "group"


class Course_Creation_Data(BaseModel):
    # required
    name: str = Field(default=None)
    view_scope: str = Field(default=View_Scope.public)
    group_id: int = Field(gt=0)
    description: str = Field(default=None)
    # optional
    banner_uri: str = Field(default=None)
    tutors: Optional[list[PositiveInt]] = None
    tags: Optional[list[PositiveInt]] = None
    category: Optional[PositiveInt] = None

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Advanced Python",
                "view_scope": "public",
                "group_id": 1,
                "description": "Take your Python skills to the next level.",
                "banner_uri": "https://example.com/banners/advanced_python.png",
                "tutors": [1, 2],
                "tags": [10, 22],
                "category": 5,
            }
        }


class Video_upload_Data(BaseModel):
    title: str = Field(default=None)
    max_duration_seconds: int = config.CLOUDFLARE_MAX_DURATION_SECONDS
    upload_length: int

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Introduction to Async",
                "max_duration_seconds": 3600,
                "upload_length": 104857600,
            }
        }


class Content_order_update_data(BaseModel):
    content_id: int
    order: int

    class Config:
        json_schema_extra = {"example": {"content_id": 101, "order": 1}}


class Content_create_data(BaseModel):
    title: str
    type: str = "video"
    description: str = ""

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Setting up Your Environment",
                "type": "video",
                "description": "A guide to getting your development environment ready.",
            }
        }


class Content_update_data(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    summary: Optional[str] = None
    thumbnail_uri: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Advanced Decorators",
                "summary": "A deep dive into Python decorators.",
            }
        }


class Course_update_data(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    enable: Optional[bool] = None
    banner_uri: Optional[str] = None
    tutors: Optional[list[PositiveInt]] = None
    tags: Optional[list[PositiveInt]] = None
    view_scope: Optional[View_Scope] = None
    category: Optional[PositiveInt] = None

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Ultimate Python Course",
                "enable": True,
                "tags": [10, 22, 34],
            }
        }


class Course_data(BaseModel):
    id: int
    created_at: datetime
    name: Optional[str]
    description: Optional[str]
    group_id: int
    enable: bool
    banner_uri: Optional[str]
    view_scope: str
    error_code: Optional[str]
    last_updated_at: Optional[datetime]
    tutors: Optional[List[Tutor_data]]
    tags: Optional[List[Tag_data]]
    category: Optional[Category_data] = None

    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "created_at": "2023-01-01T10:00:00Z",
                "name": "Introduction to Python",
                "description": "A comprehensive course for beginners.",
                "group_id": 1,
                "enable": True,
                "banner_uri": "https://example.com/banners/python_intro.png",
                "view_scope": "public",
                "error_code": None,
                "last_updated_at": "2023-01-10T10:00:00Z",
                "tutors": [
                    {
                        "id": 1,
                        "created_at": "2023-01-01T09:00:00Z",
                        "name": "Jane Doe",
                        "description": "Senior Software Engineer",
                    }
                ],
                "tags": [
                    {"id": 1, "name": "Python", "created_at": "2023-01-01T09:00:00Z"}
                ],
                "category": {
                    "id": 1,
                    "created_at": "2023-01-01T09:00:00Z",
                    "name": "Programming",
                },
            }
        }


class Course_query_response_data(BaseModel):
    data: List[Course_data]
    count: int

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "id": 1,
                        "created_at": "2023-01-01T10:00:00Z",
                        "name": "Introduction to Python",
                        "description": "A comprehensive course for beginners.",
                        "group_id": 1,
                        "enable": True,
                        "banner_uri": "https://example.com/banners/python_intro.png",
                        "view_scope": "public",
                        "error_code": None,
                        "last_updated_at": "2023-01-10T10:00:00Z",
                        "tutors": [],
                        "tags": [],
                        "category": None,
                    }
                ],
                "count": 1,
            }
        }


class Content_data(BaseModel):
    id: int
    title: Optional[str]
    course_id: int
    order: int
    data: Optional[str]
    type: str
    status: str
    description: Optional[str]
    err_code: Optional[str]
    max_duration_seconds: Optional[int]
    ready_to_stream_at: Optional[datetime]
    last_updated_at: Optional[datetime]
    summary: Optional[str]
    thumbnail_uri: Optional[str]
    created_at: datetime

    class Config:
        json_schema_extra = {
            "example": {
                "id": 101,
                "title": "First Chapter",
                "course_id": 1,
                "order": 1,
                "data": "video_stream_id_123",
                "type": "video",
                "status": "available",
                "description": "This is the first chapter.",
                "err_code": None,
                "max_duration_seconds": 1200,
                "ready_to_stream_at": "2023-01-02T10:00:00Z",
                "last_updated_at": "2023-01-02T10:00:00Z",
                "summary": "Chapter 1 summary.",
                "thumbnail_uri": "https://example.com/thumbnails/101.png",
                "created_at": "2023-01-02T09:00:00Z",
            }
        }


class Content_query_response_data(BaseModel):
    data: List[Content_data]
    count: int

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "id": 101,
                        "title": "First Chapter",
                        "course_id": 1,
                        "order": 1,
                        "data": "video_stream_id_123",
                        "type": "video",
                        "status": "available",
                        "description": "This is the first chapter.",
                        "err_code": None,
                        "max_duration_seconds": 1200,
                        "ready_to_stream_at": "2023-01-02T10:00:00Z",
                        "last_updated_at": "2023-01-02T10:00:00Z",
                        "summary": "Chapter 1 summary.",
                        "thumbnail_uri": "https://example.com/thumbnails/101.png",
                        "created_at": "2023-01-02T09:00:00Z",
                    }
                ],
                "count": 1,
            }
        }


class Content_update_response_data(BaseModel):
    data: Content_data
    signed_upload_link: str
    upload_token: str

    class Config:
        json_schema_extra = {
            "example": {
                "data": {
                    "id": 102,
                    "title": "New Chapter",
                    "course_id": 1,
                    "order": 2,
                    "data": None,
                    "type": "video",
                    "status": "upload_pending",
                    "description": "A new chapter to be uploaded.",
                    "err_code": None,
                    "max_duration_seconds": None,
                    "ready_to_stream_at": None,
                    "last_updated_at": None,
                    "summary": None,
                    "thumbnail_uri": None,
                    "created_at": "2023-01-15T10:00:00Z",
                },
                "signed_upload_link": "https://upload.example.com/signed_url",
                "upload_token": "abc.def.ghi",
            }
        }


class FinishCourseResponse(BaseModel):
    """Response model for the finish_course endpoint"""

    success: bool
    course_id: int
    uid: str
    finished_at: datetime

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "course_id": 123,
                "uid": "user456",
                "finished_at": "2023-05-10T14:30:00Z",
            }
        }


class TransactionRecord(BaseModel):
    """Model for a transaction record"""

    created_at: datetime
    from_: str = Field(..., alias="from")
    to: str
    value: int
    original_value: Optional[int] = None
    txid: str
    coupon: Optional[str] = None
    data: Optional[Dict[str, Any]] = None

    class Config:
        json_schema_extra = {
            "example": {
                "created_at": "2023-05-10T14:30:00Z",
                "from": "user456",
                "to": "course_owner789",
                "value": 500,
                "original_value": 1000,
                "txid": "tx_123456789",
                "coupon": "cpn_50off",
                "data": {
                    "tx_type": "course_unlock",
                    "description": "Unlocked course: Introduction to Programming",
                },
            }
        }
        populate_by_name = True


class UnlockCourseResponse(BaseModel):
    """Response model for the unlock_course endpoint"""

    success: bool
    course_id: int
    uid: str
    unlocked_at: datetime
    cost: int
    remaining_balance: int
    transaction_record: Optional[TransactionRecord] = None
    coupon_used: Optional[bool] = None

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "course_id": 123,
                "uid": "user456",
                "unlocked_at": "2023-05-10T14:30:00Z",
                "cost": 500,
                "remaining_balance": 1500,
                "transaction_record": {
                    "created_at": "2023-05-10T14:30:00Z",
                    "from": "user456",
                    "to": "course_owner789",
                    "value": 500,
                    "original_value": 1000,
                    "txid": "tx_123456789",
                    "coupon": "cpn_50off",
                    "data": {
                        "tx_type": "course_unlock",
                        "description": "Unlocked course: Introduction to Programming",
                    },
                },
                "coupon_used": True,
            }
        }


class VideoWebhookResponse(BaseModel):
    """Response model for the video webhook handler"""

    status: str
    message: str

    class Config:
        json_schema_extra = {
            "example": {
                "status": "success",
                "message": "Webhook processed successfully",
            }
        }


class UnlockedCoursesResponse(BaseModel):
    """Response model for the get_unlocked_courses endpoint"""

    success: bool
    courses: List[Course_data]
    total: int

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "courses": [
                    {
                        "id": 123,
                        "name": "Introduction to Programming",
                        "description": "Learn the basics of programming",
                        "banner_uri": "https://example.com/banner.jpg",
                        "view_scope": "public",
                        "created_at": "2023-05-10T14:30:00Z",
                        "last_updated_at": "2023-05-10T14:30:00Z",
                        "tutors": [],
                        "tags": [],
                        "category": None,
                    }
                ],
                "total": 1,
            }
        }


class VideoStatusResponse(BaseModel):
    """Response model for video status endpoints"""

    status: str
    complete_percentage: Optional[int] = None

    class Config:
        json_schema_extra = {
            "example": {
                "status": "processing",
                "complete_percentage": 75,
            }
        }


class VideoUploadLinkResponse(BaseModel):
    """Response model for video upload link endpoints"""

    signed_upload_link: str
    upload_token: str

    class Config:
        json_schema_extra = {
            "example": {
                "signed_upload_link": "https://upload.example.com/courses/123/456/video/upload?token=abc123",
                "upload_token": "abc.def.ghi",
            }
        }


class CaptionUploadResponse(BaseModel):
    """Response model for caption upload endpoints"""

    success: bool
    language_code: str
    message: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "language_code": "en",
                "message": "Caption uploaded successfully",
            }
        }


class CaptionListResponse(BaseModel):
    """Response model for listing available captions"""

    captions: List[Dict[str, Any]]

    class Config:
        json_schema_extra = {
            "example": {
                "captions": [
                    {"language": "en", "label": "English"},
                    {"language": "zh-TW", "label": "Traditional Chinese"},
                ]
            }
        }


class ThumbnailUploadResponse(BaseModel):
    """Response model for thumbnail upload endpoints"""

    uri: str
    success: bool
    message: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "uri": "https://cdn.example.com/thumbnails/123.jpg",
                "success": True,
                "message": "Thumbnail uploaded successfully",
            }
        }


class VideoViewMinsData(BaseModel):
    """Model for video view minutes data"""

    date: date
    total_view_mins: int
    unique_viewers: Optional[int] = None

    class Config:
        json_schema_extra = {
            "example": {
                "date": "2023-05-10",
                "total_view_mins": 1250,
                "unique_viewers": 42,
            }
        }


class VideoViewMinsResponse(BaseModel):
    """Response model for video view minutes endpoints"""

    data: List[VideoViewMinsData]
    count: int
    page: int
    items_per_page: int

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "date": "2023-05-10",
                        "total_view_mins": 1250,
                        "unique_viewers": 42,
                    }
                ],
                "count": 1,
                "page": 1,
                "items_per_page": 10,
            }
        }


class PreviewGifResponse(BaseModel):
    """Response model for preview GIF endpoints"""

    gif_url: str

    class Config:
        json_schema_extra = {
            "example": {
                "gif_url": "https://stream.cloudflare.com/abc123/animated.gif?duration=10s&height=1080&fit=clip",
            }
        }


class View_status_data(BaseModel):
    content_id: int
    completed: bool
    completed_at: Optional[datetime]
    last_view_at: Optional[datetime]
    first_view_at: Optional[datetime]
    watched_second: int
    total_watched_second: int

    class Config:
        json_schema_extra = {
            "example": {
                "content_id": 101,
                "completed": False,
                "completed_at": None,
                "last_view_at": "2023-09-15T10:00:00Z",
                "first_view_at": "2023-09-10T14:30:00Z",
                "watched_second": 300,
                "total_watched_second": 1200,
            }
        }


class ContentWithSignedUrlResponse(BaseModel):
    """Response model for content with signed streaming URL"""

    type: str
    title: Optional[str]
    description: Optional[str]
    order: int
    status: str
    course_id: int
    summary: Optional[str]
    thumbnail_uri: Optional[str]
    signed_uri: Optional[str] = None
    expires_at: Optional[int] = None
    max_duration_seconds: Optional[int] = None
    last_stop_at_second: Optional[int] = None
    preview_gif: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "type": "video",
                "title": "Introduction to Python",
                "description": "Learn the basics of Python programming",
                "order": 1,
                "status": "available",
                "course_id": 123,
                "summary": "This lesson covers Python fundamentals",
                "thumbnail_uri": "https://cdn.example.com/thumbnails/123.jpg",
                "signed_uri": "https://stream.example.com/signed/abc123",
                "expires_at": 1695729600,
                "max_duration_seconds": 3600,
                "last_stop_at_second": 300,
                "preview_gif": "https://stream.cloudflare.com/abc123/animated.gif?duration=10s&height=1080&fit=clip",
            }
        }


class FinishContentResponse(BaseModel):
    """Response model for finish content endpoints"""

    status: str
    data: Dict[str, Any]

    class Config:
        json_schema_extra = {
            "example": {
                "status": "success",
                "data": {
                    "content_id": 123,
                    "finished_at": "2023-05-10T14:30:00Z",
                    "progress": 100,
                },
            }
        }


class ContentOrderUpdateResponse(BaseModel):
    """Response model for content order update endpoints"""

    success: bool
    new_order: List[Dict[str, Any]]

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "new_order": [
                    {"content_id": 101, "order": 1},
                    {"content_id": 102, "order": 2},
                    {"content_id": 103, "order": 3},
                ],
            }
        }


class ContractMailingAddressData(BaseModel):
    """Model for contract mailing address data"""

    address: str
    postcode: PositiveInt
    recipient_name: str
