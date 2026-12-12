from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from src.schemas.sync import PartialUpdate, SyncRead


class BoardCreate(BaseModel):
    client_id: UUID
    name: str = Field(min_length=1, max_length=200)
    description: str = ""


class BoardUpdate(PartialUpdate):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None

    _reject_null = field_validator("name", "description")(PartialUpdate.reject_null)


class BoardRead(SyncRead):
    name: str
    description: str
