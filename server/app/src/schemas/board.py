from pydantic import field_validator

from src.schemas.sync import PartialUpdate, SyncCreate, SyncRead, Title


class BoardCreate(SyncCreate):
    name: Title
    description: str = ""


class BoardUpdate(PartialUpdate):
    name: Title | None = None
    description: str | None = None

    _reject_null = field_validator("name", "description")(PartialUpdate.reject_null)


class BoardRead(SyncRead):
    name: str
    description: str
