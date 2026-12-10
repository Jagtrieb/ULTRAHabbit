from pydantic import BaseModel, ConfigDict, EmailStr, Field
from typing import Literal

class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email:EmailStr
    password: str = Field(min_length=1, max_length=128)
    device_name: str = Field(default="Unknown device", min_length=1, max_length=100)

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int  