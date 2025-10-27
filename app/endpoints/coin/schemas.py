from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, EmailStr
from enum import Enum
from datetime import datetime

from app.utils.config import config


class Tutor_data(BaseModel):
    id: int
    created_at: datetime
    name: str
    description: str
    website: str
    avatar_uri: Optional[str] = Field(
        default="https://lh3.googleusercontent.com/a/ACg8ocL8kSH2wQj3Ll-3Fpw1Ao1r4ouVXYJg4mLpVpzb8bbUPUaEoqfamA=s96-c"
    )
    title: str


class Tutor_create_data(BaseModel):
    name: str
    description: Optional[str] = None
    website: Optional[str] = None
    avatar_uri: Optional[str] = None
    title: Optional[str] = None


class Tutor_update_data(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    website: Optional[str] = None
    avatar_uri: Optional[str] = None
    title: Optional[str] = None


class Tutor_query_response_data(BaseModel):
    data: List[Tutor_data]
    count: int


class UserBalanceResponse(BaseModel):
    """Response model for user coin balance"""

    uid: str
    balance: int

    class Config:
        json_schema_extra = {
            "example": {
                "uid": "user123",
                "balance": 500,
                "created_at": "2023-01-01T00:00:00Z",
                "updated_at": "2023-01-15T10:30:00Z",
            }
        }
