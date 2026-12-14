from typing import Annotated

from pydantic import FiniteFloat, StringConstraints, field_validator

from src.schemas.sync import DatabaseId, PartialUpdate, SyncCreate, SyncRead


CategoryName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class BoardCategoryCreate(SyncCreate):
    board_id: DatabaseId
    name: CategoryName
    position: FiniteFloat


class BoardCategoryUpdate(PartialUpdate):
    name: CategoryName | None = None
    position: FiniteFloat | None = None

    _reject_null = field_validator("name", "position")(PartialUpdate.reject_null)


class BoardCategoryRead(SyncRead):
    board_id: int
    name: str
    position: float
