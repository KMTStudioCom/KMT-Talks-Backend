from pydantic import BaseModel, Field, EmailStr


class Token_Data(BaseModel):
    uid: str
    local_id: str


class User_Data(BaseModel):
    uid: str
    email: EmailStr
    full_name: str = Field(default=None)
    avatar_uri: str = Field(
        default="https://lh3.googleusercontent.com/a/ACg8ocL8kSH2wQj3Ll-3Fpw1Ao1r4ouVXYJg4mLpVpzb8bbUPUaEoqfamA=s96-c"
    )
