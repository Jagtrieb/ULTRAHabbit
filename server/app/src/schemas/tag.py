from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, StringConstraints, field_validator

from src.schemas.sync import DatabaseId, PartialUpdate, SyncCreate, SyncRead


def lowercase_name(value: object) -> object:
    return value.strip().lower() if isinstance(value, str) else value


TagName = Annotated[str, StringConstraints(min_length=1, max_length=50), BeforeValidator(lowercase_name)]


class TagCreate(SyncCreate):
    name: TagName


class TagUpdate(PartialUpdate):
    name: TagName | None = None

    _reject_null = field_validator("name")(PartialUpdate.reject_null)


class TagRead(SyncRead):
    name: str


class TaskTagCreate(BaseModel):
    tag_id: DatabaseId


class TaskTagsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tag_ids: list[DatabaseId]


class TaskTagRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: int
    tag_id: int
