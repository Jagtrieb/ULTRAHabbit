from datetime import datetime

from pydantic import AwareDatetime, BaseModel, Field, FiniteFloat, field_validator

from src.schemas.sync import DatabaseId, PartialUpdate, SyncCreate, SyncRead, Title


class SubtaskCreate(SyncCreate):
    title: Title


class TaskCreate(SyncCreate):
    category_id: DatabaseId
    title: Title
    description: str = ""
    priority: int = Field(default=0, ge=0, le=3)
    status: bool = False
    position: FiniteFloat
    deadline: AwareDatetime | None = None
    dependency_ids: list[DatabaseId] = Field(default_factory=list)


class TaskUpdate(PartialUpdate):
    category_id: DatabaseId | None = None
    title: Title | None = None
    description: str | None = None
    status: bool | None = None
    priority: int | None = Field(default=None, ge=0, le=3)
    position: FiniteFloat | None = None
    deadline: AwareDatetime | None = None
    dependency_ids: list[DatabaseId] = Field(default_factory=list)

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
    dependency_ids: list[int] = Field(default_factory=list)


class SubtaskRead(BaseModel):
    parent: TaskRead
    child: TaskRead
