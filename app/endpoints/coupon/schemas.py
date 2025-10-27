from typing import Optional, List, Union, Dict, Any
from pydantic import BaseModel, Field, EmailStr, conint, constr, validator
from enum import Enum
from datetime import datetime

from app.utils.config import config


class CouponType(str, Enum):
    full_order = "full_order"
    percentage = "percentage"
    specific_course = "specific_course"
    exact_amount = "exact_amount"


class Coupon_Creation_Data(BaseModel):
    coupon_code: str
    name: str
    description: Optional[str] = None
    coupon_type: CouponType
    amount: Optional[int] = None
    percentage: Optional[int] = None
    valid_from: datetime
    valid_until: datetime
    max_usage: Optional[conint(ge=1)] = 1
    per_user_limit: Optional[int] = 1
    is_active: bool = True
    target_course: Optional[int] = None
    created_by: str


class Coupon_base(BaseModel):
    name: str
    coupon_type: str
    valid_from: datetime
    valid_until: datetime
    coupon_code: str
    description: Optional[str] = None
    amount: Optional[int] = None
    percentage: Optional[int] = None
    max_usage: Optional[int] = None
    per_user_limit: Optional[int] = None
    target_course: Optional[int] = None
    is_active: bool = True


class Coupon_create_data(Coupon_base):
    pass


class Coupon_update_data(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    coupon_type: Optional[CouponType] = None
    amount: Optional[int] = None
    percentage: Optional[int] = None
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None
    max_usage: Optional[int] = None
    per_user_limit: Optional[int] = None
    target_course: Optional[int] = None
    is_active: Optional[bool] = None


class Coupon_data(Coupon_base):
    id: int
    created_at: datetime
    updated_at: datetime
    used_count: int
    created_by: str
    deleted_at: Optional[datetime] = None


class Coupon_query_response_data(BaseModel):
    data: List[Coupon_data]
    count: int


class CouponInfoResponse(BaseModel):
    """Response model for get_coupon_info endpoint"""

    id: Optional[int] = None
    coupon_code: str
    name: str
    description: Optional[str] = None
    coupon_type: CouponType
    amount: Optional[int] = None
    percentage: Optional[int] = None
    valid_from: datetime
    valid_until: datetime
    max_usage: Optional[int] = None
    per_user_limit: Optional[int] = None
    target_course: Optional[int] = None
    is_active: bool
    used_count: int
    created_at: datetime
    updated_at: datetime
    created_by: str
    deleted_at: Optional[datetime] = None

    class Config:
        json_schema_extra = {
            "example": {
                "id": 1,
                "coupon_code": "WELCOME50",
                "name": "歡迎優惠",
                "description": "新用戶專屬50%折扣",
                "coupon_type": "percentage",
                "percentage": 50,
                "valid_from": "2023-01-01T00:00:00Z",
                "valid_until": "2023-12-31T23:59:59Z",
                "max_usage": 1000,
                "per_user_limit": 1,
                "is_active": True,
                "used_count": 250,
                "created_at": "2023-01-01T00:00:00Z",
                "updated_at": "2023-01-01T00:00:00Z",
                "created_by": "admin123",
            }
        }


class CreateCouponResponse(Coupon_data):
    """Response model for create_coupon endpoint"""

    class Config:
        json_schema_extra = {
            "example": {
                "id": 2,
                "coupon_code": "SUMMER25",
                "name": "夏季特惠",
                "description": "夏季課程25%折扣",
                "coupon_type": "percentage",
                "percentage": 25,
                "valid_from": "2023-06-01T00:00:00Z",
                "valid_until": "2023-08-31T23:59:59Z",
                "max_usage": 500,
                "per_user_limit": 1,
                "is_active": True,
                "used_count": 0,
                "created_at": "2023-05-15T00:00:00Z",
                "updated_at": "2023-05-15T00:00:00Z",
                "created_by": "admin123",
            }
        }


class UpdateCouponResponse(Coupon_data):
    """Response model for update_coupon endpoint"""

    class Config:
        json_schema_extra = {
            "example": {
                "id": 2,
                "coupon_code": "SUMMER25",
                "name": "夏季特惠延長",
                "description": "夏季課程25%折扣 - 延長至9月底",
                "coupon_type": "percentage",
                "percentage": 25,
                "valid_from": "2023-06-01T00:00:00Z",
                "valid_until": "2023-09-30T23:59:59Z",
                "max_usage": 1000,
                "per_user_limit": 1,
                "is_active": True,
                "used_count": 300,
                "created_at": "2023-05-15T00:00:00Z",
                "updated_at": "2023-06-20T10:30:00Z",
                "created_by": "admin123",
            }
        }


class DisableCouponResponse(BaseModel):
    """Response model for disable_coupon endpoint"""

    success: bool
    coupon_code: str
    deleted_at: datetime

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "coupon_code": "SUMMER25",
                "deleted_at": "2023-07-01T12:00:00Z",
            }
        }


class EmptyResponse(BaseModel):
    """Response model for empty response"""

    pass
