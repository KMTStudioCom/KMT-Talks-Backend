from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr
from enum import Enum
from datetime import datetime

from app.utils.config import config


class Tutor_data(BaseModel):
    id: int
    created_at: datetime
    name: str
    description: Optional[str] = None
    website: Optional[str] = None
    avatar_uri: Optional[str] = Field(
        default="https://lh3.googleusercontent.com/a/ACg8ocL8kSH2wQj3Ll-3Fpw1Ao1r4ouVXYJg4mLpVpzb8bbUPUaEoqfamA=s96-c"
    )
    title: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "created_at": "2023-01-01T12:00:00Z",
                "name": "Dr. Jane Smith",
                "description": "Expert in Machine Learning with 10 years of experience.",
                "website": "https://janesmith.dev",
                "avatar_uri": "https://example.com/avatars/janesmith.png",
                "title": "Lead Data Scientist",
            }
        }


class Tutor_create_data(BaseModel):
    name: str
    description: Optional[str] = None
    website: Optional[str] = None
    avatar_uri: Optional[str] = None
    title: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "name": "John Doe",
                "description": "Full-stack developer and course creator.",
                "website": "https://johndoe.io",
                "avatar_uri": "https://example.com/avatars/johndoe.png",
                "title": "Software Engineer",
            }
        }


class Tutor_update_data(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    website: Optional[str] = None
    avatar_uri: Optional[str] = None
    title: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "website": "https://new-johndoe-portfolio.com",
                "title": "Senior Software Engineer",
            }
        }


class Tutor_query_response_data(BaseModel):
    data: List[Tutor_data]
    count: int

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "id": 1,
                        "created_at": "2023-01-01T12:00:00Z",
                        "name": "Dr. Jane Smith",
                        "description": "Expert in Machine Learning with 10 years of experience.",
                        "website": "https://janesmith.dev",
                        "avatar_uri": "https://example.com/avatars/janesmith.png",
                        "title": "Lead Data Scientist",
                    }
                ],
                "count": 1,
            }
        }
