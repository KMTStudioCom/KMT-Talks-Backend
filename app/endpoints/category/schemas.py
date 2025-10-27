from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr
from enum import Enum
from app.endpoints.tags.schemas import Tag_data


class Category_creation_data(BaseModel):
    name: str
    description: Optional[str] = None
    icon_uri: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Programming",
                "description": "Courses related to software development.",
                "icon_uri": "https://example.com/icons/programming.png",
            }
        }


class Category_update_data(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    icon_uri: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Web Development",
                "description": "Everything about building for the web.",
            }
        }


class Category_data(BaseModel):
    id: int
    created_at: datetime
    name: str
    description: Optional[str] = None
    icon_uri: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "created_at": "2023-01-01T12:00:00Z",
                "name": "Data Science",
                "description": "Learn how to work with data.",
                "icon_uri": "https://example.com/icons/data_science.png",
            }
        }


class Category_query_data(BaseModel):
    data: List[Category_data]
    count: int

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "id": 1,
                        "created_at": "2023-01-01T12:00:00Z",
                        "name": "Data Science",
                        "description": "Learn how to work with data.",
                        "icon_uri": "https://example.com/icons/data_science.png",
                    }
                ],
                "count": 1,
            }
        }
