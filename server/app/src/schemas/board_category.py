from uuid import UUID

from pydantic import BaseModel, Field, FiniteFloat, field_validator

from src.schemas.sync import DatabaseId, PartialUpdate, SyncRead


class BoardCategoryCreate(BaseModel):
    client_id: UUID
    board_id: DatabaseId
    name: str = Field(min_length=1, max_length=100)
    position: FiniteFloat


class BoardCategoryUpdate(PartialUpdate):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    position: FiniteFloat | None = None

    _reject_null = field_validator("name", "position")(PartialUpdate.reject_null)


class BoardCategoryRead(SyncRead):
    board_id: int
    name: str
    position: float
