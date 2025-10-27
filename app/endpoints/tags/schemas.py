from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr
from enum import Enum
from datetime import datetime

from app.utils.config import config


class Tag_create_data(BaseModel):
    name: str
    description: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Beginner",
                "description": "Content suitable for beginners.",
            }
        }


class Tag_update_data(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {"description": "Suitable for absolute beginners."}
        }


class Tag_data(BaseModel):
    name: str
    description: Optional[str] = None
    id: int
    created_at: datetime

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Python",
                "description": "Python programming language.",
                "id": 1,
                "created_at": "2023-01-01T12:00:00Z",
            }
        }


class Tag_query_response_data(BaseModel):
    data: List[Tag_data]
    count: int

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "name": "Python",
                        "description": "Python programming language.",
                        "id": 1,
                        "created_at": "2023-01-01T12:00:00Z",
                    }
                ],
                "count": 1,
            }
        }
