from pydantic import BaseModel, Field

from src.schemas.board import BoardRead
from src.schemas.board_category import BoardCategoryRead
from src.schemas.tag import TagRead
from src.schemas.task import TaskRead


class SyncedTask(TaskRead):
    tag_ids: list[int]
    dependency_ids: list[int] = Field(default_factory=list)


class SyncChanges(BaseModel):
    next_usn: int
    boards: list[BoardRead]
    board_categories: list[BoardCategoryRead]
    tasks: list[SyncedTask]
    tags: list[TagRead]
