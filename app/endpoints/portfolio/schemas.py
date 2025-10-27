from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr
from enum import Enum
from datetime import datetime

from app.utils.config import config


class Portfolio_Update_Data(BaseModel):
    display_name: Optional[str] = None
    description: Optional[str] = None
    links: Optional[List[str]] = None
    alias: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "display_name": "John Doe",
                "description": "Software Engineer and Python enthusiast.",
                "links": ["https://github.com/johndoe"],
                "alias": "johndoe",
            }
        }


class Portfolio_General_Info(BaseModel):
    uid: str
    display_name: str
    description: str
    links: List[str]
    alias: str

    class Config:
        json_schema_extra = {
            "example": {
                "uid": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
                "display_name": "Jane Doe",
                "description": "Data Scientist and avid learner.",
                "links": ["https://linkedin.com/in/janedoe"],
                "alias": "janedoe",
            }
        }


class Portfolio_Archivement_List(BaseModel):
    name: str
    description: str
    icon: str
    date: str

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Certified Python Developer",
                "description": "Achieved certification from the Python Institute.",
                "icon": "https://example.com/icons/python_cert.png",
                "date": "2023-05-20",
            }
        }


class Last_View_Content_Info(BaseModel):
    content_id: int
    last_view_at: datetime
    first_view_at: datetime
    watched_second: int
    total_watched_second: int
    title: str
    description: str
    order: int
    summary: Optional[str] = None
    max_duration_seconds: Optional[int] = None

    class Config:
        json_schema_extra = {
            "example": {
                "content_id": 101,
                "last_view_at": "2023-09-15T10:00:00Z",
                "first_view_at": "2023-09-10T14:30:00Z",
                "watched_second": 300,
                "total_watched_second": 1200,
                "title": "Introduction to Asynchronous Code",
                "description": "Learn the basics of async programming.",
                "order": 1,
                "summary": "This chapter covers the event loop.",
                "max_duration_seconds": 1800,
            }
        }


class Portfolio_Recent_Talks_Activity_List(BaseModel):
    course_id: int
    first_view_at: datetime
    last_view_at: datetime
    name: str
    description: str
    banner_uri: str
    last_view_content_info: Last_View_Content_Info

    class Config:
        json_schema_extra = {
            "example": {
                "course_id": 1,
                "first_view_at": "2023-09-10T14:30:00Z",
                "last_view_at": "2023-09-15T10:00:00Z",
                "name": "Advanced FastAPI",
                "description": "Deep dive into advanced features of FastAPI.",
                "banner_uri": "https://example.com/banners/fastapi_advanced.png",
                "last_view_content_info": {
                    "content_id": 101,
                    "last_view_at": "2023-09-15T10:00:00Z",
                    "first_view_at": "2023-09-10T14:30:00Z",
                    "watched_second": 300,
                    "total_watched_second": 1200,
                    "title": "Dependencies with Yield",
                    "description": "Understanding dependencies that do cleanup.",
                    "order": 2,
                    "summary": "This chapter explains how to use `yield`.",
                    "max_duration_seconds": 900,
                },
            }
        }


class Portfolio_Recent_Events_Activity_List(BaseModel):
    event_name: str
    event_description: str
    event_date: str
    event_location: str
    event_link: str

    class Config:
        json_schema_extra = {
            "example": {
                "event_name": "PyCon 2023",
                "event_description": "Annual Python conference.",
                "event_date": "2023-04-19",
                "event_location": "Salt Lake City, UT",
                "event_link": "https://us.pycon.org/2023/",
            }
        }


class Portfolio_Response_Data(BaseModel):
    general_info: Portfolio_General_Info
    archivement_list: List[Portfolio_Archivement_List]
    recent_talks_activity_list: List[Portfolio_Recent_Talks_Activity_List]
    recent_events_activity_list: List[Portfolio_Recent_Events_Activity_List]
