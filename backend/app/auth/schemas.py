"""
Auth request/response schemas.
"""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserInfo"


class UserInfo(BaseModel):
    id: int
    username: str
    email: str
    role: str
    created_at: datetime
    sheet_count: Optional[int] = 0
    upload_count: Optional[int] = 0

    class Config:
        from_attributes = True


# Rebuild forward refs
TokenResponse.model_rebuild()
