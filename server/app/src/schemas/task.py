from datetime import datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, FiniteFloat, field_validator

from src.schemas.sync import DatabaseId, DatabaseInteger, PartialUpdate, SyncRead


class TaskCreate(BaseModel):
    client_id: UUID
    category_id: DatabaseId
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    priority: DatabaseInteger = 0
    status: bool = False
    position: FiniteFloat
    deadline: AwareDatetime | None = None


class TaskUpdate(PartialUpdate):
    category_id: DatabaseId | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: bool | None = None
    priority: DatabaseInteger | None = None
    position: FiniteFloat | None = None
    deadline: AwareDatetime | None = None

    _reject_null = field_validator(
        "category_id", "title", "description", "priority", "status", "position"
    )(PartialUpdate.reject_null)


class TaskRead(SyncRead):
    category_id: int
    title: str
    description: str
    status: bool
    priority: int
    position: float
    deadline: datetime | None
