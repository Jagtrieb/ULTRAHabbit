from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


DatabaseId = Annotated[int, Field(gt=0, le=2**31 - 1)]
DatabaseInteger = Annotated[int, Field(ge=-(2**31), le=2**31 - 1)]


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
