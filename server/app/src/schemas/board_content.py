from pydantic import BaseModel
from uuid import UUID

from src.schemas.board import BoardRead
from src.schemas.board_category import BoardCategoryRead
from src.schemas.sync_changes import SyncedTask
from src.schemas.tag import TagRead

class ContentRead(BaseModel):
    board: BoardRead
    categories: list[BoardCategoryRead]
    tasks: list[SyncedTask]
    tags: list[TagRead]
    base_usn: int