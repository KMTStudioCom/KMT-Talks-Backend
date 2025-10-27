from typing import Optional
from pydantic import BaseModel, NonNegativeInt
from datetime import datetime
from enum import Enum

from app.utils.config import config


class Update_content_view_record_data(BaseModel):
    content_id: NonNegativeInt
    course_id: NonNegativeInt
    last_watched_second: NonNegativeInt
    add_total_watched_second: NonNegativeInt

    class Config:
        json_schema_extra = {
            "example": {
                "content_id": 101,
                "course_id": 1,
                "last_watched_second": 300,
                "add_total_watched_second": 60,
            }
        }


class Content_status_data(BaseModel):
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


class Course_status_data(BaseModel):
    course_id: int
    completed: bool
    completed_at: Optional[datetime]
    last_view_at: Optional[datetime]
    first_view_at: Optional[datetime]
    name: Optional[str]
    description: Optional[str]
    banner_uri: Optional[str]
    tutor: Optional[list]
    finished_content: list[Content_status_data]
    on_going_content: list[Content_status_data]

    class Config:
        json_schema_extra = {
            "example": {
                "course_id": 1,
                "completed": False,
                "completed_at": None,
                "last_view_at": "2023-09-15T10:00:00Z",
                "first_view_at": "2023-09-10T14:30:00Z",
                "name": "Introduction to FastAPI",
                "description": "A beginner-friendly course on FastAPI.",
                "banner_uri": "https://example.com/banner.jpg",
                "tutor": [{"name": "John Doe"}],
                "finished_content": [
                    {
                        "content_id": 101,
                        "completed": True,
                        "completed_at": "2023-09-12T16:00:00Z",
                        "last_view_at": "2023-09-12T16:00:00Z",
                        "first_view_at": "2023-09-10T14:30:00Z",
                        "watched_second": 900,
                        "total_watched_second": 900,
                    }
                ],
                "on_going_content": [
                    {
                        "content_id": 102,
                        "completed": False,
                        "completed_at": None,
                        "last_view_at": "2023-09-15T10:00:00Z",
                        "first_view_at": "2023-09-14T18:00:00Z",
                        "watched_second": 300,
                        "total_watched_second": 300,
                    }
                ],
            }
        }
