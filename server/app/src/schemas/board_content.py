from pydantic import BaseModel, Field

from src.schemas.board import BoardRead
from src.schemas.board_category import BoardCategoryRead
from src.schemas.sync_changes import SyncedTask
from src.schemas.tag import TagRead


class ContentRead(BaseModel):
    board: BoardRead
    categories: list[BoardCategoryRead]
    tasks: list[SyncedTask]
    blocked_task_ids: list[int] = Field(default_factory=list)
    tags: list[TagRead]
    base_usn: int
