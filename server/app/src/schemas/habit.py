from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, AwareDatetime, field_validator

from src.models.habit import HabitType


class HabitCreate(BaseModel):
    client_id: UUID
    title: str = Field(min_length=1, max_length=200)
    type: HabitType
    description: str = ""
    target_value: int | None = Field(default=None, gt=0)
    started_at: AwareDatetime
    priority: int = 0
    is_pinned: bool = False


class HabitUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    type: HabitType | None = None
    description: str | None = None
    target_value: int | None = Field(default=None, gt=0)
    started_at: AwareDatetime | None = None
    priority: int | None = None
    is_pinned: bool | None = None

    @field_validator("title", "type", "description", "started_at", "priority", "is_pinned")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class HabitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: UUID
    user_id: int
    title: str
    type: HabitType
    description: str
    target_value: int | None
    started_at: datetime
    priority: int
    is_pinned: bool
    created_at: datetime
    updated_at: datetime
