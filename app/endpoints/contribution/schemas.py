from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr, PositiveInt
from enum import Enum
from datetime import datetime

from app.utils.config import config


class File_Submission_Data(BaseModel):
    # Note: All contributions now use group 5, so group-related fields are no longer needed
    # group_id is hardcoded to 5 in the backend
    course_description: Optional[str] = None


class File_Submission_Preview_Data(BaseModel):
    pass  # No specific fields needed for preview


class File_Upload_Data(BaseModel):
    google_drive_file_id: Optional[str] = None
    file_name: Optional[str] = None
    code: str


class Gdrive_sheet_Data(BaseModel):
    video_order: PositiveInt
    file_name: Optional[str] = None
    video_title: Optional[str] = None
    summary: Optional[str] = None
    video_description: Optional[str] = None


class Gdrive_sheet_Data_List(BaseModel):
    video_list: List[Gdrive_sheet_Data]


class Mailing_Address_Data(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    postcode: str = Field(..., min_length=3, max_length=10)
    address: str = Field(..., min_length=1, max_length=200)
