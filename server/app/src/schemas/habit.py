from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.models.habit import HabitType


class HabitCreate(BaseModel):
    client_id: UUID
    title: str = Field(min_length=1, max_length=200)
    type: HabitType
    description: str = ""
    target_value: int | None = Field(default=None, gt=0)
    started_at: datetime
    priority: int = 0
    is_pinned: bool = False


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
