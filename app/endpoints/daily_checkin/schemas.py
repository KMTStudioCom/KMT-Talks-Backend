from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, EmailStr
from enum import Enum
from datetime import datetime

from app.utils.config import config
from app.endpoints.tx.schemas import Transaction_Data


class CheckinRecord(BaseModel):
    """Model for a single checkin record"""

    date: datetime


class DailyCheckinResponse(BaseModel):
    """Response model for daily checkin endpoint"""

    balance: int
    this_month_checkin: List[CheckinRecord]
    transaction_data: Transaction_Data

    class Config:
        json_schema_extra = {
            "example": {
                "balance": 600,
                "this_month_checkin": [
                    {"date": "2023-05-01T08:30:00Z"},
                    {"date": "2023-05-02T09:15:00Z"},
                ],
                "transaction_data": {
                    "txid": "7d8f6b946a7277857ab220691a2c501335fdf9f085a098a760137f4aa629f943",
                    "from": "00000000-0000-0000-0000-000000000000",
                    "to": "4a6994a6-6097-4fcb-b2c6-e522c2b268a8",
                    "value": 100,
                    "original_value": None,
                    "coupon": None,
                    "data": None,
                    "created_at": "2025-04-21T11:22:32.601859Z",
                },
            }
        }


class DailyCheckinInfoResponse(BaseModel):
    """Response model for daily checkin info endpoint"""

    uid: str
    last_checkin: Optional[datetime]
    today_already_checkedin: bool
    today_checkin_at: Optional[datetime]
    this_month_checkin: Optional[List[CheckinRecord]]

    class Config:
        json_schema_extra = {
            "example": {
                "uid": "123e4567-e89b-12d3-a456-426614174000",
                "last_checkin": "2023-05-02T09:15:00Z",
                "today_already_checkedin": True,
                "today_checkin_at": "2023-05-02T09:15:00Z",
                "this_month_checkin": [
                    {"date": "2023-05-01T08:30:00Z"},
                    {"date": "2023-05-02T09:15:00Z"},
                    {"date": "2023-05-03T09:15:00Z"},
                ],
            }
        }
