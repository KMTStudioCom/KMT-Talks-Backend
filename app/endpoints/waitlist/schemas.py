from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr
from enum import Enum
from datetime import datetime

from app.utils.config import config


class Waitlist_Response_Data(BaseModel):
    id: int
    uid: str
    created_at: datetime
    email: str

    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "uid": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
                "created_at": "2023-10-27T10:00:00Z",
                "email": "user@example.com",
            }
        }
