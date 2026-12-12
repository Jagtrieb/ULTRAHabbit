from datetime import datetime
from functools import cache
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

@cache
def _known_zones() -> frozenset[str]:
    return frozenset(available_timezones())

def validate_timezone(value: str) -> str:
    if value not in _known_zones():
        raise ValueError("Unknown timezone")
    return value

class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    timezone: str = Field(default="UTC", max_length=64)

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, value: str) -> str:
        return validate_timezone(value)


class UserProfile(BaseModel):
    id: int
    username: str
    email: EmailStr
    timezone: str


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str | None = Field(default=None, min_length=3, max_length=50)
    email: EmailStr | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=64)

    @field_validator("username", "email", "timezone")
    @classmethod
    def reject_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Field cannot be null")
        return value

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, value: str) -> str:
        return validate_timezone(value)

class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    timezone: str
    created_at: datetime
    updated_at: datetime
