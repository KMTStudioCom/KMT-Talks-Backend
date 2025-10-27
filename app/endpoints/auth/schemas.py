from typing import Literal
from pydantic import BaseModel, Field, EmailStr


class User_Data(BaseModel):
    uid: str
    email: EmailStr
    full_name: str = Field(default=None)
    avatar_uri: str = Field(
        default="https://lh3.googleusercontent.com/a/ACg8ocL8kSH2wQj3Ll-3Fpw1Ao1r4ouVXYJg4mLpVpzb8bbUPUaEoqfamA=s96-c"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "uid": "a1b2c3d4-e5f6-7890-1234-567890abcdef",
                "email": "user@example.com",
                "full_name": "John Doe",
                "avatar_uri": "https://example.com/avatar.jpg",
            }
        }


class Token_issue_data(BaseModel):
    access_token: str
    token_type: Literal["bearer"]
    global_roles: list[str]

    class Config:
        json_schema_extra = {
            "example": {
                "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "token_type": "bearer",
                "global_roles": ["user"],
            }
        }
