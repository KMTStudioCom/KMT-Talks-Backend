from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, EmailStr, UUID4
from enum import Enum
from datetime import datetime

from app.utils.config import config


class Transaction_Data(BaseModel):
    txid: str
    from_: str = Field(..., alias="from")
    to: str
    value: int
    original_value: Optional[int] = None
    coupon: Optional[str] = None
    data: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        json_schema_extra = {
            "example": {
                "txid": "7d8f6b946a7277857ab220691a2c501335fdf9f085a098a760137f4aa629f943",
                "from": "00000000-0000-0000-0000-000000000000",
                "to": "4a6994a6-6097-4fcb-b2c6-e522c2b268a8",
                "value": 100,
                "original_value": None,
                "coupon": None,
                "data": None,
                "created_at": "2025-04-21T11:22:32.601859Z",
            }
        }
        populate_by_name = True


class Transaction_Query_Response_Data(BaseModel):
    data: List[Transaction_Data]
    count: int

    class Config:
        json_schema_extra = {
            "example": {
                "data": [
                    {
                        "txid": "7d8f6b946a7277857ab220691a2c501335fdf9f085a098a760137f4aa629f943",
                        "from": "00000000-0000-0000-0000-000000000000",
                        "to": "4a6994a6-6097-4fcb-b2c6-e522c2b268a8",
                        "value": 100,
                        "original_value": None,
                        "coupon": None,
                        "data": None,
                        "created_at": "2025-04-21T11:22:32.601859Z",
                    },
                    {
                        "txid": "8e5f9c7d2a3b1e6f4d8c9a7b5e3f1d2c4b8a9e7f6d5c3b2a1e9f8d7c6b5a4f3",
                        "from": "4a6994a6-6097-4fcb-b2c6-e522c2b268a8",
                        "to": "00000000-0000-0000-0000-000000000000",
                        "value": 200,
                        "original_value": None,
                        "coupon": None,
                        "data": None,
                        "created_at": "2025-04-20T09:15:43.123456Z",
                    },
                ],
                "count": 2,
            }
        }


class Transaction_Pagination(BaseModel):
    page: int = Field(default=1, ge=1, description="頁碼，從1開始")
    items_per_page: int = Field(
        default=10, ge=1, le=100, description="每頁項目數量，最大100"
    )

    class Config:
        json_schema_extra = {"example": {"page": 1, "items_per_page": 10}}


class Transaction_Error_Response(BaseModel):
    detail: str

    class Config:
        json_schema_extra = {"example": {"detail": "交易記錄不存在或無權限查看"}}
