from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


DatabaseId = Annotated[int, Field(gt=0, le=2**31 - 1)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class SyncCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_id: UUID


class SyncRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: UUID
    user_id: int
    created_at: datetime
    updated_at: datetime
    usn: int
    deleted_at: datetime | None


class PartialUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @staticmethod
    def reject_null(value):
        if value is None:
            raise ValueError("Field cannot be null")
        return value
